<script setup>
import { computed } from 'vue'

/** 常用状态 → Element Plus tag 类型的统一映射，未知状态回退为 info */
const STATUS_TYPE_MAP = {
  待开始: 'info',
  分析完成: 'success',
  分析中: 'primary',
  待调度: 'info',
  运行中: 'primary',
  待命: 'info',
  正常: 'success',
  重点关注: 'danger',
  待随访: 'warning',
  随访中: 'primary',
  待复诊: 'warning',
  已结案: 'success',
  进行中: 'primary',
  待专家确认: 'warning',
  已完成: 'success',
  已归档: 'info',
  待审核: 'warning',
  待医生审核: 'warning',
  审核中: 'primary',
  已确认: 'success',
  已通过: 'success',
  已驳回: 'danger',
  启用: 'success',
  禁用: 'danger',
  已入驻: 'success',
  停用: 'info',
  异常: 'danger',
}

const props = defineProps({
  status: {
    type: String,
    required: true,
  },
  size: {
    type: String,
    default: 'small',
  },
  effect: {
    type: String,
    default: 'plain',
  },
  round: {
    type: Boolean,
    default: true,
  },
})

const type = computed(() => STATUS_TYPE_MAP[props.status] ?? 'info')
</script>

<template>
  <el-tag :type="type" :size="size" :effect="effect" :round="round">{{ status }}</el-tag>
</template>
