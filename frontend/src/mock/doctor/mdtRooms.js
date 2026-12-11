/**
 * 医生端 AI 辅助会诊 · 多人会诊室演示数据（虚构，未接入后端）
 * - 患者通过 patientId 关联 mock/doctor/patients.js
 * - 消息 type 预留给后续阶段区分 doctor / ai
 */

export const currentDoctorId = 'D01'

export const currentDoctor = {
  id: 'D01',
  name: '王医生',
  department: '心血管内科',
  title: '主治医师',
  tone: 'teal',
}

/** 发起会诊时可邀请的虚构医生 */
export const inviteDoctors = [
  { id: 'D02', name: '李主任', department: '呼吸内科', title: '主任医师', tone: 'amber' },
  { id: 'D03', name: '赵主任', department: '医学影像科', title: '主任医师', tone: 'violet' },
  { id: 'D04', name: '陈医生', department: '临床药学部', title: '主管药师', tone: 'slate' },
  { id: 'D05', name: '孙主任', department: '肾内科', title: '主任医师', tone: 'teal' },
  { id: 'D06', name: '刘医生', department: '临床药学部', title: '主管药师', tone: 'amber' },
]

export const mdtTasks = [
  {
    id: 'MDT-20261207-01',
    patientId: 'P20260001',
    topic: '反复胸痛伴气短：冠心病风险评估',
    status: '进行中',
    stage: 3,
    initiatorId: 'D01',
    endedAt: '',
    startedAt: '2026-12-07 09:40',
    chiefComplaint: '反复胸闷、气短 2 周，活动后加重，休息后可缓解。',
    doctors: [
      { id: 'D01', name: '王医生', department: '心血管内科', title: '主治医师', tone: 'teal' },
      { id: 'D02', name: '李主任', department: '呼吸内科', title: '主任医师', tone: 'amber' },
      { id: 'D03', name: '赵主任', department: '医学影像科', title: '主任医师', tone: 'violet' },
      { id: 'D04', name: '陈医生', department: '临床药学部', title: '主管药师', tone: 'slate' },
    ],
    messages: [
      {
        id: 'M-01',
        type: 'doctor',
        doctorId: 'D01',
        name: '王医生',
        department: '心血管内科',
        time: '09:40',
        content:
          '患者胸部 CT 提示右肺上叶 6 mm 磨玻璃结节，同时有活动后胸闷，需要一起评估心肺两方面风险。',
        replyTo: null,
      },
      {
        id: 'M-02',
        type: 'doctor',
        doctorId: 'D02',
        name: '李主任',
        department: '呼吸内科',
        time: '09:44',
        content: '从呼吸角度，结节边界清晰、密度均匀，良性可能性大，建议 6 个月后复查 CT 即可。',
        replyTo: null,
      },
      {
        id: 'M-03',
        type: 'doctor',
        doctorId: 'D03',
        name: '赵主任',
        department: '医学影像科',
        time: '09:47',
        content: '同意，结节没有明显分叶和毛刺，可以先随访；冠脉方面建议补充 CTA 明确有无狭窄。',
        replyTo: null,
      },
      {
        id: 'M-04',
        type: 'doctor',
        doctorId: 'D04',
        name: '陈医生',
        department: '临床药学部',
        time: '09:52',
        content: '患者目前服用的降压药与拟用药物没有明显相互作用，注意监测血压和电解质即可。',
        replyTo: null,
      },
      {
        id: 'M-05',
        type: 'doctor',
        doctorId: 'D01',
        name: '王医生',
        department: '心血管内科',
        time: '09:56',
        content: '如果结节 6 个月复查稳定，是否可以把随访间隔延长到 12 个月？',
        replyTo: {
          name: '李主任',
          content: '建议 6 个月后复查 CT 即可。',
        },
      },
      {
        id: 'M-06',
        type: 'doctor',
        doctorId: 'D02',
        name: '李主任',
        department: '呼吸内科',
        time: '10:00',
        content: '可以，若连续两次复查均稳定，可延长至 12 个月，并在病历中记录随访依据。',
        replyTo: {
          name: '王医生',
          content: '是否可以把随访间隔延长到 12 个月？',
        },
      },
      {
        id: 'M-AI-01',
        type: 'main_agent',
        agentId: 'COORD',
        name: '会诊协调智能体',
        department: 'AI 协作',
        tone: 'accent',
        time: '10:02',
        content:
          '已汇总三位专科意见：影像倾向良性、呼吸建议随访、心血管建议完善 CTA。当前分歧集中在检查优先级，建议先完成 CTA 再安排 6 个月随访。',
        replyTo: null,
      },
      {
        id: 'M-AI-02',
        type: 'specialist_agent',
        agentId: 'A-CARDIO',
        name: '心血管智能体',
        department: '心血管内科',
        tone: 'teal',
        time: '10:03',
        content:
          '补充心血管专科意见：若 CTA 排除显著狭窄，可先按随访处理，暂不启动抗血小板治疗。',
        replyTo: null,
      },
    ],
  },
  {
    id: 'MDT-20261207-02',
    patientId: 'P20260005',
    topic: '慢性肾脏病合并高血压的用药调整',
    status: '已完成',
    reportId: 'RPT-MDT-MDT-20261207-02',
    reportStatus: 'pending_review',
    stage: 5,
    initiatorId: 'D01',
    endedAt: '2026-12-07 10:45',
    startedAt: '2026-12-07 10:05',
    chiefComplaint: '双下肢轻度水肿、乏力 3 天，血压控制不稳。',
    doctors: [
      { id: 'D01', name: '王医生', department: '心血管内科', title: '主治医师', tone: 'teal' },
      { id: 'D05', name: '孙主任', department: '肾内科', title: '主任医师', tone: 'violet' },
      { id: 'D06', name: '刘医生', department: '临床药学部', title: '主管药师', tone: 'amber' },
    ],
    messages: [
      {
        id: 'M-11',
        type: 'doctor',
        doctorId: 'D01',
        name: '王医生',
        department: '心血管内科',
        time: '10:05',
        content: '患者肌酐较上次升高，血压波动明显，今天双下肢出现轻度水肿，需要重新评估用药。',
        replyTo: null,
      },
      {
        id: 'M-12',
        type: 'doctor',
        doctorId: 'D05',
        name: '孙主任',
        department: '肾内科',
        time: '10:09',
        content: '建议先停用可能影响肾灌注的药物，复查肌酐、尿蛋白与血钾，避免使用肾毒性药物。',
        replyTo: null,
      },
      {
        id: 'M-13',
        type: 'doctor',
        doctorId: 'D06',
        name: '刘医生',
        department: '临床药学部',
        time: '10:13',
        content: '现有降压方案没有明显相互作用，但需根据肾功能调整剂量，建议监测血钾变化。',
        replyTo: null,
      },
      {
        id: 'M-14',
        type: 'doctor',
        doctorId: 'D01',
        name: '王医生',
        department: '心血管内科',
        time: '10:17',
        content: '如果血压仍然控制不佳，能否先加用利尿剂观察 3 天？',
        replyTo: {
          name: '孙主任',
          content: '复查肌酐、尿蛋白与血钾，避免使用肾毒性药物。',
        },
      },
      {
        id: 'M-15',
        type: 'doctor',
        doctorId: 'D05',
        name: '孙主任',
        department: '肾内科',
        time: '10:21',
        content: '可以小剂量试用，同时记录每日出入量，若肌酐继续上升需及时停用并复诊。',
        replyTo: {
          name: '王医生',
          content: '能否先加用利尿剂观察 3 天？',
        },
      },
      {
        id: 'M-AI-11',
        type: 'main_agent',
        agentId: 'COORD',
        name: '会诊协调智能体',
        department: 'AI 协作',
        tone: 'accent',
        time: '10:23',
        content:
          '已完成肾内科与用药安全意见汇总：两位智能体均提示监测肾功能与血钾，分歧仅在小剂量利尿剂试用时机，建议记录每日出入量后再决定。',
        replyTo: null,
      },
      {
        id: 'M-AI-12',
        type: 'specialist_agent',
        agentId: 'A-NEPH',
        name: '肾内科智能体',
        department: '肾内科',
        tone: 'violet',
        time: '10:24',
        content:
          '补充肾内科意见：若 3 天内肌酐持续上升或尿量减少，建议停用利尿剂并提前复诊评估。',
        replyTo: null,
      },
    ],
  },
]

export function getMdtTask(taskId) {
  return mdtTasks.find((task) => task.id === taskId) ?? null
}
