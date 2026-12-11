import { ref } from 'vue'
import { defineStore } from 'pinia'
import { doctorRelationsSeed } from '@/mock/patient/doctorRelations'
import { getDoctorById } from '@/mock/patient/doctors'

function nowText() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

export const useDoctorRelationsStore = defineStore('doctorRelations', () => {
  const relations = ref(doctorRelationsSeed.map((item) => ({ ...item })))

  function latestForDoctor(patientId, doctorId) {
    return (
      relations.value
        .filter((item) => item.patientId === patientId && item.doctorId === doctorId)
        .sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0] ?? null
    )
  }

  function getAcceptedDoctors(patientId) {
    return relations.value
      .filter((item) => item.patientId === patientId && item.status === 'accepted')
      .map((relation) => ({ relation, doctor: getDoctorById(relation.doctorId) }))
      .filter((item) => item.doctor)
      .sort((a, b) => b.relation.updatedAt.localeCompare(a.relation.updatedAt))
  }

  function getPatientApplications(patientId) {
    return relations.value
      .filter((item) => item.patientId === patientId && item.initiator === 'patient')
      .slice()
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  function getDoctorInvitations(patientId) {
    return relations.value
      .filter((item) => item.patientId === patientId && item.initiator === 'doctor')
      .slice()
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  function getAcceptedPatients(doctorId) {
    return relations.value
      .filter((item) => item.doctorId === doctorId && item.status === 'accepted')
      .slice()
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
  }

  function getReceivedApplications(doctorId) {
    return relations.value
      .filter((item) => item.doctorId === doctorId && item.initiator === 'patient')
      .slice()
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  function getOutgoingInvitations(doctorId) {
    return relations.value
      .filter((item) => item.doctorId === doctorId && item.initiator === 'doctor')
      .slice()
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  function invitePatient({ doctorId, patientId, message = '医生邀请患者建立关联' }) {
    const existing = latestForDoctor(patientId, doctorId)
    if (existing && ['pending', 'accepted'].includes(existing.status)) return existing

    const now = nowText()
    const relation = {
      id: `R-${Date.now()}`,
      doctorId,
      patientId,
      initiator: 'doctor',
      status: 'pending',
      message,
      createdAt: now,
      updatedAt: now,
    }
    relations.value = [relation, ...relations.value]
    return relation
  }

  function acceptPatientApplication(relationId) {
    const relation = relations.value.find((item) => item.id === relationId)
    if (!relation || relation.initiator !== 'patient' || relation.status !== 'pending') {
      return false
    }
    relation.status = 'accepted'
    relation.updatedAt = nowText()
    return true
  }

  function rejectPatientApplication(relationId) {
    const relation = relations.value.find((item) => item.id === relationId)
    if (!relation || relation.initiator !== 'patient' || relation.status !== 'pending') {
      return false
    }
    relation.status = 'rejected'
    relation.updatedAt = nowText()
    return true
  }

  function cancelInvitation(relationId) {
    const relation = relations.value.find((item) => item.id === relationId)
    if (!relation || relation.initiator !== 'doctor' || relation.status !== 'pending') {
      return false
    }
    relation.status = 'cancelled'
    relation.updatedAt = nowText()
    return true
  }

  function applyToDoctor({ patientId, doctorId, message = '患者申请添加医生' }) {
    const existing = latestForDoctor(patientId, doctorId)
    if (existing && ['pending', 'accepted'].includes(existing.status)) return existing

    const now = nowText()
    const relation = {
      id: `R-${Date.now()}`,
      doctorId,
      patientId,
      initiator: 'patient',
      status: 'pending',
      message,
      createdAt: now,
      updatedAt: now,
    }
    relations.value = [relation, ...relations.value]
    return relation
  }

  function acceptInvitation(relationId) {
    const relation = relations.value.find((item) => item.id === relationId)
    if (!relation || relation.initiator !== 'doctor' || relation.status !== 'pending') {
      return false
    }
    relation.status = 'accepted'
    relation.updatedAt = nowText()
    return true
  }

  function rejectInvitation(relationId) {
    const relation = relations.value.find((item) => item.id === relationId)
    if (!relation || relation.initiator !== 'doctor' || relation.status !== 'pending') {
      return false
    }
    relation.status = 'rejected'
    relation.updatedAt = nowText()
    return true
  }

  function cancelApplication(relationId) {
    const relation = relations.value.find((item) => item.id === relationId)
    if (!relation || relation.initiator !== 'patient' || relation.status !== 'pending') {
      return false
    }
    relation.status = 'cancelled'
    relation.updatedAt = nowText()
    return true
  }

  return {
    relations,
    latestForDoctor,
    getAcceptedDoctors,
    getPatientApplications,
    getDoctorInvitations,
    getAcceptedPatients,
    getReceivedApplications,
    getOutgoingInvitations,
    applyToDoctor,
    invitePatient,
    acceptInvitation,
    rejectInvitation,
    cancelApplication,
    acceptPatientApplication,
    rejectPatientApplication,
    cancelInvitation,
  }
})
