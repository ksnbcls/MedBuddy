import { beforeEach, describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import {
  MDT_STORE_KEY,
  useMdtStore,
} from '../stores/mdt'
import {
  RELATIONS_STORE_KEY,
  useDoctorRelationsStore,
} from '../stores/doctorRelations'
import { AUDIT_STORE_KEY, useAuditStore } from '../stores/audit'

function freshStores() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return {
    mdt: useMdtStore(pinia),
    relations: useDoctorRelationsStore(pinia),
    audit: useAuditStore(pinia),
  }
}

describe('Store 持久化兼容', () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it('MDT 任务、收费确认、工作区最终意见和消息刷新后保留', async () => {
    let stores = freshStores()
    const task = stores.mdt.createTask({
      patientId: 'P20260001',
      topic: '持久化 MDT 测试',
      reason: '验证刷新恢复',
      scheduledAt: '2026-12-22 10:00',
      doctorIds: ['D02'],
      chiefDoctorId: 'D01',
      feeType: 'paid',
      feeAmount: 188,
      summary: '主诉摘要',
    })
    expect(stores.mdt.acceptInvitation(task.id)).toBe(true)
    stores.mdt.setDoctorWorkspace([
      {
        id: task.id,
        taskId: task.taskId,
        patientId: task.patientId,
        topic: task.topic,
        finalOpinions: [
          {
            id: 'FO-PERSIST-1',
            taskId: task.id,
            version: 1,
            status: '审核中',
            content: { analysis: '经过刷新后仍保留的最终意见' },
          },
        ],
        messages: [{ id: 'LOCAL-MSG-1', content: '持久化消息' }],
        collaborationStatus: 'awaiting_review',
        aiStep: 4,
        aiRound: 1,
      },
    ])
    await nextTick()

    stores = freshStores()
    const restored = stores.mdt.getTask(task.id)
    expect(restored).toBeTruthy()
    expect(restored.feeType).toBe('paid')
    expect(restored.feeAmount).toBe(188)
    expect(restored.feeConfirmedAmount).toBe(188)
    expect(restored.feeConfirmedAt).toBeTruthy()
    expect(restored.finalOpinions[0].id).toBe('FO-PERSIST-1')
    expect(restored.messages[0].content).toBe('持久化消息')
    expect(stores.mdt.doctorWorkspace[0].finalOpinions[0].content.analysis).toContain(
      '刷新后仍保留',
    )
  })

  it('医患关联申请与处理状态刷新后保留', async () => {
    let stores = freshStores()
    const relation = stores.relations.applyToDoctor({
      patientId: 'P20260099',
      doctorId: 'D02',
      message: '持久化关联申请',
    })
    expect(stores.relations.acceptPatientApplication(relation.id)).toBe(true)
    await nextTick()

    stores = freshStores()
    const restored = stores.relations.latestForDoctor('P20260099', 'D02')
    expect(restored).toBeTruthy()
    expect(restored.status).toBe('accepted')
    expect(restored.message).toBe('持久化关联申请')
  })

  it('审计日志刷新后保留', async () => {
    let stores = freshStores()
    stores.audit.pushLog({
      module: '支付订单',
      action: '持久化审计测试',
      target: '订单持久化',
      operator: '测试管理员',
      role: '管理员',
    })
    await nextTick()

    stores = freshStores()
    expect(stores.audit.getLogs().some((item) => item.action === '持久化审计测试')).toBe(true)
    expect(stores.audit.getLogs().length).toBeGreaterThan(20)
  })

  it('损坏的本地数据回退到种子数据，旧数组格式可兼容读取', async () => {
    window.localStorage.setItem(MDT_STORE_KEY, '{broken')
    window.localStorage.setItem(RELATIONS_STORE_KEY, '{broken')
    window.localStorage.setItem(AUDIT_STORE_KEY, '{broken')
    let stores = freshStores()
    expect(stores.mdt.tasks.length).toBeGreaterThan(0)
    expect(stores.relations.relations.length).toBeGreaterThan(0)
    expect(stores.audit.getLogs().length).toBeGreaterThan(0)

    window.localStorage.setItem(
      RELATIONS_STORE_KEY,
      JSON.stringify([
        {
          id: 'R-OLD',
          doctorId: 'D02',
          patientId: 'P20260099',
          initiator: 'patient',
          status: 'accepted',
          createdAt: '2026-01-01 10:00',
        },
      ]),
    )
    stores = freshStores()
    expect(stores.relations.relations[0].id).toBe('R-OLD')
    expect(stores.relations.relations[0].updatedAt).toBe('2026-01-01 10:00')
  })
})
