import type { InterviewReport } from '../types/interview'
import { getSessionUser } from './auth'

export type ReviewGrade = 0 | 3 | 4 | 5
export interface ReviewCard {
  id: string
  sourceKey: string
  sourceTitle: string
  question: string
  answer: string
  repetitions: number
  intervalDays: number
  easeFactor: number
  dueAt: string
  createdAt: string
  lastReviewedAt: string | null
}

const STORAGE_KEY = 'interviewReviewCards.v1'
const DAY_MS = 24 * 60 * 60 * 1000
const storageKey = () => `${STORAGE_KEY}.${getSessionUser()?.username ?? 'anonymous'}`

export function scheduleReview(card: ReviewCard, grade: ReviewGrade, now = new Date()): ReviewCard {
  const easeFactor = Math.max(1.3, card.easeFactor + 0.1 - (5 - grade) * (0.08 + (5 - grade) * 0.02))
  let repetitions = card.repetitions
  let intervalDays = card.intervalDays
  if (grade < 3) {
    repetitions = 0
    intervalDays = 1
  } else {
    repetitions += 1
    intervalDays = repetitions === 1 ? 1 : repetitions === 2 ? 6 : Math.max(1, Math.round(intervalDays * easeFactor))
  }
  return {
    ...card,
    repetitions,
    intervalDays,
    easeFactor,
    dueAt: new Date(now.getTime() + intervalDays * DAY_MS).toISOString(),
    lastReviewedAt: now.toISOString(),
  }
}

export function dueReviewCards(cards: ReviewCard[], now = new Date()): ReviewCard[] {
  const time = now.getTime()
  return cards.filter(card => Date.parse(card.dueAt) <= time).sort((a, b) => Date.parse(a.dueAt) - Date.parse(b.dueAt))
}

export function reviewCardsFromReport(report: InterviewReport, sessionId: string, now = new Date()): ReviewCard[] {
  const createdAt = now.toISOString()
  const cards: ReviewCard[] = []
  for (const [index, turn] of report.turnReviews.entries()) {
    if (turn.score >= 60) continue
    cards.push({
      id: `review-${sessionId}-turn-${index}`,
      sourceKey: `${sessionId}:turn:${index}`,
      sourceTitle: '模拟面试 · 逐题薄弱项',
      question: turn.question,
      answer: [`你的回答摘要：${turn.answerSummary}`, `改进建议：${turn.improvedAnswerHint}`].join('\n'),
      repetitions: 0, intervalDays: 0, easeFactor: 2.5, dueAt: createdAt, createdAt, lastReviewedAt: null,
    })
  }
  const dimensions = new Map(report.dimensions.map(item => [item.name, item.comment]))
  for (const [index, weakness] of report.weaknesses.entries()) {
    const advice = dimensions.get(weakness) ?? '请结合本次面试回答，补充具体例子和可核实的结果。'
    cards.push({
      id: `review-${sessionId}-weakness-${index}`,
      sourceKey: `${sessionId}:weakness:${index}`,
      sourceTitle: '模拟面试 · 复盘弱项',
      question: `请复述并举例说明：${weakness}`,
      answer: advice,
      repetitions: 0, intervalDays: 0, easeFactor: 2.5, dueAt: createdAt, createdAt, lastReviewedAt: null,
    })
  }
  return cards
}

export function readReviewCards(): ReviewCard[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(storageKey()) ?? '[]')
    return Array.isArray(parsed) ? parsed.filter(card => card && typeof card.sourceKey === 'string' && typeof card.dueAt === 'string') as ReviewCard[] : []
  } catch { return [] }
}

export function writeReviewCards(cards: ReviewCard[]) {
  localStorage.setItem(storageKey(), JSON.stringify(cards))
}

export function addReportCards(report: InterviewReport, sessionId: string): number {
  const existing = readReviewCards()
  const known = new Set(existing.map(card => card.sourceKey))
  const fresh = reviewCardsFromReport(report, sessionId).filter(card => !known.has(card.sourceKey))
  if (fresh.length) writeReviewCards([...fresh, ...existing])
  return fresh.length
}
