<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { patients } from '@/mock/doctor/patients'
import { useReportsStore } from '@/stores/reports'
import { useBillingStore } from '@/stores/billing'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  reportId: { type: String, default: '' },
  doctorId: { type: String, default: 'D01' },
  doctorName: { type: String, default: '王医生' },
})

const emit = defineEmits(['update:modelValue'])
const reportsStore = useReportsStore()
const billingStore = useBillingStore()

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const report = computed(() =>
  reportsStore.getReportForDoctor(props.reportId, props.doctorId),
)
const patient = computed(() =>
  report.value ? patients.find((item) => item.id === report.value.patientId) : null,
)
const activeTask = computed(() => reportsStore.getActiveReviewTask(report.value))
const isMine = computed(() => report.value?.reviewerId === props.doctorId)
const canAcceptTask = computed(
  () =>
    activeTask.value?.status === 'pending_accept' &&
    activeTask.value.doctorId === props.doctorId,
)
const canEdit = computed(
  () =>
    isMine.value &&
    report.value?.reportType === 'ai_consultation' &&
    ['returned', 'reviewing'].includes(report.value?.status),
)
const paymentLabel = computed(() =>
  report.value ? billingStore.paymentLabelForReport(report.value) : '—',
)

const statusMeta = {
  pending_review: { label: '待审核', type: 'warning' },
  reviewing: { label: '审核中', type: 'primary' },
  approved: { label: '已通过待签发', type: 'success' },
  returned: { label: '已退回', type: 'danger' },
  published: { label: '已发布', type: 'info' },
}

const actionLabels = {
  created: '创建草稿',
  edited: '编辑正文',
  started_review: '开始审核',
  review_assigned: '分配审核任务',
  review_accepted: '接受审核任务',
  review_rejected: '拒绝审核任务',
  review_cancelled: '取消审核任务',
  reviewer_requested: '选择审核医生',
  approved: '审核通过',
  returned: '退回修改',
  resubmitted: '重新提交',
  published: '报告开放',
  claimed: '认领报告',
}

const taskStatusLabels = {
  pending_accept: '待接受审核任务',
  accepted: '已接受，审核中',
  rejected: '已拒绝审核任务',
  completed: '审核任务已完成',
  cancelled: '审核任务已取消',
}

const editMode = ref(false)
const reviewComment = ref('')
const editForm = reactive({
  summary: '',
  sections: [],
  adviceText: '',
  conclusion: '',
  followUpText: '',
})

function initEditForm() {
  if (!report.value) return
  editForm.summary = report.value.content.summary
  editForm.sections = report.value.content.sections.map((section) => ({
    key: section.key,
    title: section.title,
    itemsText: section.items.join('\n'),
  }))
  editForm.adviceText = report.value.content.advice.join('\n')
  editForm.conclusion = report.value.content.conclusion
  editForm.followUpText = report.value.content.followUp.join('\n')
}

function resetState() {
  editMode.value = false
  reviewComment.value = ''
  initEditForm()
}

watch(
  () => [props.modelValue, props.reportId, report.value?.version],
  () => {
    if (props.modelValue) resetState()
  },
  { immediate: true },
)

function startEdit() {
  initEditForm()
  editMode.value = true
}

function addSection() {
  editForm.sections.push({
    key: `section-${Date.now()}`,
    title: '',
    itemsText: '',
  })
}

function removeSection(index) {
  editForm.sections.splice(index, 1)
}

function splitLines(value) {
  return value
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

function saveEdit() {
  if (!report.value) return
  const sections = editForm.sections.map((section) => ({
    key: section.key,
    title: section.title.trim(),
    items: splitLines(section.itemsText),
  }))
  const ok = reportsStore.editReport(
    report.value.reportId,
    {
      summary: editForm.summary.trim(),
      sections,
      advice: splitLines(editForm.adviceText),
      conclusion: editForm.conclusion.trim(),
      followUp: splitLines(editForm.followUpText),
    },
    { actorId: props.doctorId, actorName: props.doctorName },
  )
  if (ok) {
    editMode.value = false
    ElMessage.success(`报告已保存，当前版本 v${report.value.version}`)
  } else {
    ElMessage.error('当前状态不允许编辑报告')
  }
}

async function acceptTask() {
  if (!report.value) return
  const ok = reportsStore.acceptReviewTask(report.value.reportId, props.doctorId, {
    actorName: props.doctorName,
  })
  if (ok) ElMessage.success('已接受审核任务，可以开始审核报告')
  else ElMessage.error('当前任务状态不允许接受')
}

async function rejectTask() {
  if (!report.value) return
  try {
    const result = await ElMessageBox.prompt('请填写拒绝审核任务的原因。', '拒绝审核任务', {
      confirmButtonText: '确认拒绝',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：当前排班冲突，无法及时完成审核',
      inputValidator: (value) => Boolean(value?.trim()) || '拒绝原因不能为空',
    })
    const ok = reportsStore.rejectReviewTask(
      report.value.reportId,
      props.doctorId,
      result.value.trim(),
      { actorName: props.doctorName },
    )
    if (ok) ElMessage.success('已拒绝审核任务，患者可重新选择审核医生')
  } catch {
    // 取消
  }
}

function startReview() {
  if (!report.value) return
  const ok = reportsStore.startReview(report.value.reportId, {
    actorId: props.doctorId,
    actorName: props.doctorName,
  })
  if (ok) ElMessage.success('已开始审核')
  else ElMessage.error('当前报告状态不允许开始审核')
}

async function approve() {
  if (!report.value) return
  try {
    await ElMessageBox.confirm('审核通过后仍需正式签发，患者暂时无法查看。', '审核通过', {
      confirmButtonText: '通过审核',
      cancelButtonText: '取消',
      type: 'info',
    })
  } catch {
    return
  }

  const ok = reportsStore.approveReport(report.value.reportId, {
    actorId: props.doctorId,
    actorName: props.doctorName,
    comment: reviewComment.value.trim(),
  })
  if (ok) ElMessage.success('审核已通过，请完成正式签发')
  else ElMessage.error('审核失败，请确认当前状态与负责医生')
}

async function returnForRevision() {
  if (!report.value) return
  try {
    const result = await ElMessageBox.prompt('请填写退回原因，患者不会看到此内容。', '退回修改', {
      confirmButtonText: '确认退回',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：需要补充检查依据',
      inputValidator: (value) => Boolean(value?.trim()) || '退回原因不能为空',
    })
    const ok = reportsStore.returnReport(report.value.reportId, {
      actorId: props.doctorId,
      actorName: props.doctorName,
      comment: result.value.trim(),
    })
    if (ok) ElMessage.success('报告已退回修改')
  } catch {
    // 取消
  }
}

async function resubmit() {
  if (!report.value) return
  const ok = reportsStore.resubmitReport(report.value.reportId, {
    actorId: props.doctorId,
    actorName: props.doctorName,
  })
  if (ok) ElMessage.success('报告已重新提交审核')
  else ElMessage.error('当前状态不允许重新提交')
}

function formatType(type) {
  return type === 'ai_consultation' ? 'AI 问诊报告' : 'MDT 会诊报告'
}

function statusLabel(status) {
  return statusMeta[status]?.label ?? status
}

function statusType(status) {
  return statusMeta[status]?.type ?? 'info'
}

function actionLabel(action) {
  return actionLabels[action] ?? action
}

function taskStatusLabel(status) {
  return taskStatusLabels[status] ?? status
}
</script>

<template>
  <el-drawer v-model="visible" class="report-review-drawer" size="780px" :append-to-body="false">
    <template #header>
      <div v-if="report" class="drawer-head">
        <div class="drawer-head__main">
          <h2>{{ report.title }}</h2>
          <span>
            {{ report.reportId }} · {{ formatType(report.reportType) }} · v{{ report.version }}
          </span>
        </div>
        <el-tag :type="statusType(report.status)" effect="plain" round>
          {{ statusLabel(report.status) }}
        </el-tag>
      </div>
    </template>

    <div v-if="report" class="drawer-body">
      <section>
        <h3>基本信息</h3>
        <div class="info-grid">
          <div class="info-item">
            <span>报告编号</span>
            <strong>{{ report.reportId }}</strong>
          </div>
          <div class="info-item">
            <span>报告类型</span>
            <strong>{{ formatType(report.reportType) }}</strong>
          </div>
          <div class="info-item">
            <span>患者</span>
            <strong>{{ patient?.name || report.patientId }}</strong>
          </div>
          <div class="info-item">
            <span>患者编号</span>
            <strong>{{ report.patientId }}</strong>
          </div>
          <div class="info-item">
            <span>来源记录</span>
            <strong>{{ report.sourceId }}</strong>
          </div>
          <div v-if="report.reportType === 'mdt_consultation'" class="info-item">
            <span>会诊科室</span>
            <strong>{{ report.department || '多学科会诊' }}</strong>
          </div>
          <div v-if="report.reportType === 'mdt_consultation'" class="info-item">
            <span>参与医生</span>
            <strong>{{ (report.participants || []).join('、') || '—' }}</strong>
          </div>
          <div class="info-item">
            <span>创建时间</span>
            <strong>{{ report.createdAt }}</strong>
          </div>
          <div class="info-item">
            <span>负责审核医生</span>
            <strong>{{ report.reviewerId || '待患者选择' }}</strong>
          </div>
          <div class="info-item">
            <span>当前状态</span>
            <el-tag :type="statusType(report.status)" size="small" effect="plain" round>
              {{ statusLabel(report.status) }}
            </el-tag>
          </div>
          <div class="info-item">
            <span>支付/开放状态</span>
            <strong>{{ paymentLabel }}</strong>
          </div>
          <div v-if="report.feeType && report.feeType !== 'platform'" class="info-item">
            <span>会诊收费方案</span>
            <strong>
              {{ report.feeType === 'paid' ? `¥${Number(report.feeAmount || 0).toFixed(2)}` : '免费' }}
            </strong>
          </div>
        </div>
      </section>

      <section>
        <div class="section-head">
          <h3>报告内容</h3>
          <el-button
            v-if="canEdit && !editMode"
            size="small"
            type="primary"
            plain
            @click="startEdit"
          >
            编辑报告
          </el-button>
        </div>

        <template v-if="editMode">
          <div class="edit-form">
            <label>
              <span>总结</span>
              <el-input v-model="editForm.summary" type="textarea" :rows="3" maxlength="500" />
            </label>

            <div v-for="(section, index) in editForm.sections" :key="section.key" class="edit-section">
              <label>
                <span>章节标题</span>
                <el-input v-model="section.title" maxlength="40" />
              </label>
              <label>
                <span>章节内容（每行一条）</span>
                <el-input v-model="section.itemsText" type="textarea" :rows="3" />
              </label>
              <el-button size="small" type="danger" text @click="removeSection(index)">
                删除章节
              </el-button>
            </div>
            <el-button size="small" @click="addSection">添加章节</el-button>

            <label>
              <span>建议（每行一条）</span>
              <el-input v-model="editForm.adviceText" type="textarea" :rows="3" />
            </label>
            <label>
              <span>结论</span>
              <el-input v-model="editForm.conclusion" type="textarea" :rows="3" />
            </label>
            <label>
              <span>随访计划（每行一条）</span>
              <el-input v-model="editForm.followUpText" type="textarea" :rows="3" />
            </label>

            <div class="edit-actions">
              <el-button @click="editMode = false">取消</el-button>
              <el-button type="primary" @click="saveEdit">保存修改</el-button>
            </div>
          </div>
        </template>

        <template v-else>
          <div class="content-block">
            <h4>总结</h4>
            <p>{{ report.content.summary }}</p>
          </div>
          <div v-for="section in report.content.sections" :key="section.key" class="content-block">
            <h4>{{ section.title }}</h4>
            <ul>
              <li v-for="item in section.items" :key="item">{{ item }}</li>
            </ul>
          </div>
          <div v-if="report.content.advice.length" class="content-block">
            <h4>建议</h4>
            <ul>
              <li v-for="item in report.content.advice" :key="item">{{ item }}</li>
            </ul>
          </div>
          <div class="content-block">
            <h4>结论</h4>
            <p>{{ report.content.conclusion }}</p>
          </div>
          <div v-if="report.content.followUp.length" class="content-block">
            <h4>随访计划</h4>
            <ul>
              <li v-for="item in report.content.followUp" :key="item">{{ item }}</li>
            </ul>
          </div>
        </template>
      </section>

      <section v-if="report.reviewTasks?.length">
        <h3>审核任务历史</h3>
        <ul class="history-list">
          <li
            v-for="(task, index) in report.reviewTasks.slice().reverse()"
            :key="`${task.id}-${index}`"
          >
            <span class="history-dot"></span>
            <div>
              <p class="history-title">
                {{ taskStatusLabel(task.status) }}
                <small v-if="task.outcome">结果：{{ task.outcome === 'approved' ? '通过' : '退回' }}</small>
              </p>
              <p class="history-meta">
                审核医生：{{ task.doctorId }} · 创建：{{ task.createdAt }}
              </p>
              <p v-if="task.closedAt" class="history-comment">关闭时间：{{ task.closedAt }}</p>
              <p v-if="task.reason" class="history-comment">{{ task.reason }}</p>
            </div>
          </li>
        </ul>
      </section>

      <section>
        <h3>版本与操作历史</h3>
        <ul class="history-list">
          <li v-for="(item, index) in report.history.slice().reverse()" :key="`${item.at}-${index}`">
            <span class="history-dot"></span>
            <div>
              <p class="history-title">
                {{ actionLabel(item.action) }}
                <small>v{{ item.version }}</small>
              </p>
              <p class="history-meta">
                {{ item.actorName || item.actorId || '系统' }} · {{ item.at }}
              </p>
              <p v-if="item.comment" class="history-comment">{{ item.comment }}</p>
            </div>
          </li>
        </ul>
      </section>

      <section v-if="report.status === 'reviewing' && isMine" class="review-comment">
        <h3>审核意见</h3>
        <el-input
          v-model="reviewComment"
          type="textarea"
          :rows="3"
          maxlength="300"
          placeholder="填写审核意见（通过时可选，退回原因必须填写）"
        />
      </section>

      <div class="drawer-actions">
        <template v-if="canAcceptTask">
          <el-button type="danger" plain @click="rejectTask">拒绝任务</el-button>
          <el-button type="primary" @click="acceptTask">接受审核任务</el-button>
        </template>
        <template v-else-if="isMine && report.reportType === 'ai_consultation'">
          <el-button
            v-if="report.status === 'pending_review' && !activeTask"
            type="primary"
            @click="startReview"
          >
            开始审核
          </el-button>
          <template v-if="report.status === 'reviewing'">
            <el-button @click="returnForRevision">退回修改</el-button>
            <el-button type="success" @click="approve">审核通过</el-button>
          </template>
          <template v-if="report.status === 'returned'">
            <el-button type="primary" @click="resubmit">重新提交审核</el-button>
          </template>
        </template>
        <span v-if="activeTask" class="readonly-note">
          当前任务：{{ taskStatusLabel(activeTask.status) }}
        </span>
        <span
          v-else-if="report.reportType === 'mdt_consultation'"
          class="readonly-note"
        >
          MDT 报告在主治医生确认最终意见时自动完成审核，无需重复审核；免费/收费开放由收费方案与支付订单决定。
        </span>
        <span v-else-if="report.status === 'approved'" class="readonly-note">
          审核已通过；AI 报告已生成支付订单，患者支付后开放完整内容。
        </span>
        <span v-if="report.status === 'published'" class="readonly-note">
          报告已开放，内容只读。
        </span>
      </div>

      <p v-if="report.publishedAt" class="published-note">
        开放时间：{{ report.publishedAt }} · 审核医生：{{ report.reviewerId || '—' }}
      </p>
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.drawer-head__main h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--mb-text);
}

.drawer-head__main span {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--mb-text-muted);
}

.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

h3 {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--mb-text);
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 24px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-start;
}

.info-item span {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.info-item strong {
  font-size: 13px;
  font-weight: 500;
  color: var(--mb-text);
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.content-block {
  padding: 10px 12px;
  margin-top: 8px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.content-block h4 {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--mb-accent);
}

.content-block p,
.content-block ul {
  margin: 0;
  padding-left: 16px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--mb-text-secondary);
}

.content-block p {
  padding-left: 0;
}

.edit-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.edit-form label,
.edit-section label {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12px;
  color: var(--mb-text-secondary);
}

.edit-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px;
  background-color: var(--mb-surface-muted);
  border-radius: var(--mb-radius-control);
}

.edit-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.history-list li {
  display: flex;
  gap: 8px;
}

.history-dot {
  flex: none;
  width: 6px;
  height: 6px;
  margin-top: 6px;
  background-color: var(--mb-accent);
  border-radius: 50%;
}

.history-title {
  margin: 0;
  font-size: 12px;
  font-weight: 500;
  color: var(--mb-text);
}

.history-title small {
  margin-left: 6px;
  font-size: 10px;
  font-weight: 400;
  color: var(--mb-text-muted);
}

.history-meta {
  margin: 2px 0 0;
  font-size: 10px;
  color: var(--mb-text-muted);
}

.history-comment {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--mb-text-secondary);
}

.review-comment {
  padding-top: 4px;
}

.drawer-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
  padding-top: 14px;
  border-top: 1px solid var(--mb-border);
}

.readonly-note,
.published-note {
  font-size: 12px;
  color: var(--mb-text-muted);
}

.published-note {
  margin: -8px 0 0;
  text-align: right;
}

@media (max-width: 640px) {
  .info-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
