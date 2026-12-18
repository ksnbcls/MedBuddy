import { describe, expect, it } from 'vitest'

import router from '../router'
import { ROLE_DEFINITIONS, roleMenus } from '../config/roleMenus'

const doctorTitles = ['工作台', '患者管理', 'AI 辅助会诊', '报告审核', '会诊记录', '个人中心']
const patientPaths = ['/home', '/consultation', '/mdt-center', '/my-cases', '/reports', '/my-doctors', '/profile']
const adminPaths = ['/admin', '/orders', '/users', '/experts-admin', '/permissions', '/audit-logs', '/settings']

describe('roleMenus 配置', () => {
  it('每个菜单项都能匹配到真实路由', () => {
    Object.entries(roleMenus).forEach(([role, menus]) => {
      menus.forEach((item) => {
        const resolved = router.resolve(item.path)
        expect(
          resolved.matched.length,
          `${role} 的菜单「${item.title}」(${item.path}) 未匹配到路由`,
        ).toBeGreaterThan(0)
        expect(resolved.name, `${role} 的菜单「${item.title}」落到了 404`).not.toBe('not-found')
      })
    })
  })

  it('每个角色的默认首页都在自己的菜单中', () => {
    Object.entries(ROLE_DEFINITIONS).forEach(([role, definition]) => {
      expect(
        roleMenus[role].some((item) => item.path === definition.home),
        `${role} 的首页 ${definition.home} 不在菜单中`,
      ).toBe(true)
    })
  })

  it('医生端菜单为规划中的 6 项', () => {
    expect(roleMenus.doctor).toHaveLength(6)
    expect(roleMenus.doctor.map((item) => item.title)).toEqual(doctorTitles)
  })

  it('医生端不再包含病例管理与专家库', () => {
    const titles = roleMenus.doctor.map((item) => item.title)
    const paths = roleMenus.doctor.map((item) => item.path)

    expect(titles).not.toContain('病例管理')
    expect(titles).not.toContain('专家库')
    expect(paths).not.toContain('/cases')
    expect(paths).not.toContain('/experts')
  })

  it('/cases 与 /experts 路由保留备用', () => {
    expect(router.resolve('/cases').name).toBe('cases')
    expect(router.resolve('/experts').name).toBe('experts')
  })

  it('患者端与管理员端菜单为规划项', () => {
    expect(roleMenus.patient).toHaveLength(7)
    expect(roleMenus.patient.map((item) => item.path)).toEqual(patientPaths)

    expect(roleMenus.admin).toHaveLength(7)
    expect(roleMenus.admin.map((item) => item.path)).toEqual(adminPaths)
    expect(roleMenus.admin.map((item) => item.title)).toEqual([
      '管理工作台',
      '支付订单',
      '用户管理',
      '专家管理',
      '角色与权限',
      '审计日志',
      '系统设置',
    ])
  })
})
