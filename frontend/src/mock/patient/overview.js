/**
 * 患者端首页演示数据（虚构）
 * 患者身份复用 mock/doctor/patients.js 中的 P20260001 张明远。
 */

export const patientHomeOverview = {
  patientId: 'P20260001',
  healthStatus: {
    label: '需关注',
    note: '血压与血脂需持续管理',
  },
  followUp: {
    date: '2026-12-15',
    department: '心血管内科',
    topic: '血压与血脂复查',
  },
  unreadReports: 2,
  medicationTimesPerDay: 3,
  healthTip: '按时测量血压、规律服药，有助于保持健康状态。',
  visits: [
    {
      id: 'V-01',
      date: '2026-12-15',
      title: '复诊提醒 · 血压与血脂复查',
      department: '心血管内科',
      tag: '待复诊',
      tagType: 'warning',
    },
    {
      id: 'V-02',
      date: '2026-12-06',
      title: '报告提醒 · 胸部 CT 报告待查看',
      department: '医学影像科',
      tag: '待查看',
      tagType: 'warning',
    },
    {
      id: 'V-03',
      date: '2026-12-05',
      title: '门诊就诊 · 胸闷待查',
      department: '心血管内科',
      tag: '随访中',
      tagType: 'primary',
    },
  ],
}
