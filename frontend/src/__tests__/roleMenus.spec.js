import { describe, expect, it } from 'vitest'

import router from '../router'
import { ROLE_DEFINITIONS, roleMenus } from '../config/roleMenus'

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

  it('三套菜单数量与规划一致', () => {
    expect(roleMenus.patient).toHaveLength(5)
    expect(roleMenus.doctor).toHaveLength(7)
    expect(roleMenus.admin).toHaveLength(7)
  })
})
