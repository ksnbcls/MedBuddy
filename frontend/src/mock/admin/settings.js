/**
 * 管理端系统设置演示数据（虚构）
 */

export const defaultSettings = {
  basic: {
    platformName: 'MedBuddy 智能问诊平台',
    mdtTimeout: 30,
    reportReviewHours: 24,
    maintenanceMode: false,
  },
  notifications: {
    expertApply: true,
    reportOverdue: true,
    systemAlert: true,
    weeklyDigest: false,
  },
  security: {
    loginFailLimit: 5,
    passwordExpireDays: 90,
    forceMfa: false,
  },
}

export function cloneSettings(source = defaultSettings) {
  return {
    basic: { ...source.basic },
    notifications: { ...source.notifications },
    security: { ...source.security },
  }
}
