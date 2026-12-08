/**
 * 患者端 AI 多智能体问诊演示数据（虚构）
 * 仅用于界面交互演示，不调用真实模型。
 */

export const quickSymptoms = [
  { label: '胸闷气短', text: '最近两周反复胸闷、气短，活动后更明显。' },
  { label: '头晕乏力', text: '这几天经常头晕、乏力，精神状态不太好。' },
  { label: '咳嗽发热', text: '咳嗽、低热三天，咽喉有点痛。' },
  { label: '血压升高', text: '在家测血压偏高，最高 150/95 mmHg。' },
]

export const agentProfiles = {
  coordinator: {
    id: 'coordinator',
    name: '会诊协调智能体',
    role: '理解问题 · 调度专科 · 整合建议',
    badge: 'AI · 主智能体',
    tone: 'accent',
  },
  cardio: {
    id: 'cardio',
    name: '心血管智能体',
    role: '心血管内科',
    badge: 'AI · 专科智能体',
    tone: 'teal',
  },
  respiratory: {
    id: 'respiratory',
    name: '呼吸智能体',
    role: '呼吸内科',
    badge: 'AI · 专科智能体',
    tone: 'amber',
  },
  neuro: {
    id: 'neuro',
    name: '神经内科智能体',
    role: '神经内科',
    badge: 'AI · 专科智能体',
    tone: 'violet',
  },
  pharmacy: {
    id: 'pharmacy',
    name: '用药安全智能体',
    role: '临床药学部',
    badge: 'AI · 专科智能体',
    tone: 'slate',
  },
  general: {
    id: 'general',
    name: '全科智能体',
    role: '全科医学科',
    badge: 'AI · 专科智能体',
    tone: 'teal',
  },
}

const scripts = [
  {
    keywords: ['胸闷', '气短', '胸痛', '心慌'],
    dispatch:
      '已接收“胸闷、气短”的描述。我的职责是协调专科智能体并整合建议，正在调度心血管、呼吸与用药安全智能体参与分析。',
    specialists: ['cardio', 'respiratory', 'pharmacy'],
    replies: {
      cardio:
        '活动后加重的胸闷、气短需要关注心肌供血，建议完善心电图与心脏超声，必要时评估冠脉 CTA。',
      respiratory:
        '结合既往右肺结节的随访记录，建议复查肺功能与胸部 CT，进一步排除肺部因素。',
      pharmacy: '请补充目前服用的降压药名称与剂量，便于判断症状是否与用药相关。',
    },
    summary:
      '阶段性小结：综合专科意见，目前考虑心肺两方面因素，以心血管评估为优先。初步建议：尽快至心血管内科门诊完善心电图与心脏超声，并携带近期血压记录；若出现持续胸痛、明显呼吸困难，请立即就医。以上为 AI 辅助分析，需由医生面诊确认。',
  },
  {
    keywords: ['头晕', '乏力', '失眠', '头痛'],
    dispatch:
      '已接收“头晕、乏力”。正在调度神经内科与心血管智能体，结合您的血压与睡眠情况综合分析。',
    specialists: ['neuro', 'cardio'],
    replies: {
      neuro:
        '间断头晕伴乏力，需要关注血压波动、睡眠质量与贫血等因素，建议监测血压并完善血常规。',
      cardio:
        '若头晕与体位变化相关，需评估血压调节与心律失常可能，必要时行动态血压监测。',
    },
    summary:
      '阶段性小结：头晕、乏力可能与血压波动或睡眠不足有关。初步建议：连续 3 天记录早晚血压、保证充足睡眠；如头晕加重或出现视物旋转、肢体无力，请及时就医。以上为 AI 辅助分析，不能替代医生诊断。',
  },
  {
    keywords: ['咳嗽', '发热', '发烧', '咽痛', '感冒'],
    dispatch:
      '已接收“咳嗽、发热”。正在调度呼吸与用药安全智能体，结合体温与用药情况给出建议。',
    specialists: ['respiratory', 'pharmacy'],
    replies: {
      respiratory:
        '咳嗽伴低热首先考虑上呼吸道感染，建议多饮水、注意休息并监测体温变化。',
      pharmacy:
        '如体温超过 38.5℃ 可使用对乙酰氨基酚，注意与现有药物间隔，避免重复用药。',
    },
    summary:
      '阶段性小结：目前表现更符合上呼吸道感染。初步建议：对症处理并观察 3 天，若持续高热、咳黄痰或出现气促，请及时到呼吸内科就诊。以上为 AI 辅助分析，需医生面诊确认。',
  },
  {
    keywords: ['血压', '高血压', '150', '95'],
    dispatch:
      '已接收家庭血压偏高的描述。正在调度心血管与用药安全智能体，结合您的慢病档案进行分析。',
    specialists: ['cardio', 'pharmacy'],
    replies: {
      cardio:
        '家庭血压 150/95 mmHg 提示血压控制未达标，建议规范测量并记录早晚血压变化。',
      pharmacy:
        '请确认当前降压药是否规律服用，避免自行加量，必要时由医生调整治疗方案。',
    },
    summary:
      '阶段性小结：血压高于目标值，需要加强监测与用药依从性。初步建议：连续一周记录早晚血压并携带记录复诊；若出现剧烈头痛、胸痛或视物模糊，请立即就医。以上为 AI 辅助分析，不能替代医生诊断。',
  },
]

const fallbackScript = {
  dispatch:
    '已了解您的情况。正在调度全科与用药安全智能体，先对症状做初步梳理。',
  specialists: ['general', 'pharmacy'],
  replies: {
    general:
      '目前的症状描述还不够具体，建议补充持续时间、诱因与伴随症状，便于进一步分析。',
    pharmacy: '如正在服药，请告知药物名称与剂量，便于评估药物相关因素。',
  },
  summary:
    '阶段性小结：目前信息有限，建议补充症状细节后再次咨询，或直接到全科医学科门诊评估。以上为 AI 辅助分析，不能替代医生诊断。',
}

export function buildConsultationReply(text) {
  const normalized = String(text).toLowerCase()
  const matched = scripts.find((script) =>
    script.keywords.some((keyword) => normalized.includes(keyword)),
  )

  return matched ?? fallbackScript
}
