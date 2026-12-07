import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  DEFAULT_ROLE,
  ROLE_DEFINITIONS,
  getRoleHome,
  getRoleMenu,
} from '@/config/roleMenus'

export const useRoleStore = defineStore('role', () => {
  const role = ref(DEFAULT_ROLE)

  const roleOptions = Object.values(ROLE_DEFINITIONS).map(({ key, label, shortLabel }) => ({
    key,
    label,
    shortLabel,
  }))

  const currentRole = computed(() => ROLE_DEFINITIONS[role.value])
  const menus = computed(() => getRoleMenu(role.value))
  const homePath = computed(() => getRoleHome(role.value))

  function setRole(nextRole) {
    if (ROLE_DEFINITIONS[nextRole]) {
      role.value = nextRole
    }
  }

  return {
    role,
    roleOptions,
    currentRole,
    menus,
    homePath,
    setRole,
  }
})
