import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { addReportCards, dueReviewCards, readReviewCards, reviewCardsFromReport, scheduleReview, writeReviewCards, type ReviewCard } from './reviewSchedule'
import type { InterviewReport } from '../types/interview'

const base: ReviewCard = {
  id: 'one', sourceKey: 'session:turn:0', sourceTitle: '模拟面试', question: '如何处理并发？', answer: '说明锁和唯一约束。',
  repetitions: 0, intervalDays: 0, easeFactor: 2.5, dueAt: '2026-01-01T00:00:00.000Z', createdAt: '2026-01-01T00:00:00.000Z', lastReviewedAt: null,
}
const report: InterviewReport = {
  overallScore: 55, recommendation: 'borderline', provider: 'llm',
  dimensions: [{ key: 'technical_depth', name: '技术深度', score: 2, comment: '补充方案取舍依据' }],
  strengths: [], weaknesses: ['技术深度'],
  turnReviews: [
    { question: '如何处理并发？', answerSummary: '提到了锁', score: 40, improvedAnswerHint: '补充唯一约束和验证结果' },
    { question: '如何测试？', answerSummary: '覆盖主流程', score: 80, improvedAnswerHint: '补充边界用例' },
  ],
  resumeFeedbackSuggestions: [],
}

describe('SM-2 review schedule', () => {
  beforeEach(() => {
    const values = new Map<string, string>()
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, value),
      removeItem: (key: string) => values.delete(key),
      clear: () => values.clear(),
    })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('uses the standard first and second successful intervals, then grows by ease factor', () => {
    const t0 = new Date('2026-01-01T00:00:00.000Z')
    const first = scheduleReview(base, 4, t0)
    const second = scheduleReview(first, 4, new Date('2026-01-02T00:00:00.000Z'))
    const third = scheduleReview(second, 5, new Date('2026-01-08T00:00:00.000Z'))
    expect(first.intervalDays).toBe(1)
    expect(second.intervalDays).toBe(6)
    expect(third.intervalDays).toBeGreaterThan(6)
    expect(third.repetitions).toBe(3)
  })

  it('resets repetitions for a failed self-test and keeps the card due tomorrow', () => {
    const failed = scheduleReview({ ...base, repetitions: 3, intervalDays: 20 }, 0, new Date('2026-02-01T00:00:00.000Z'))
    expect(failed.repetitions).toBe(0)
    expect(failed.intervalDays).toBe(1)
    expect(failed.dueAt).toBe('2026-02-02T00:00:00.000Z')
  })

  it('extracts weak interview turns and dimensions, and import is idempotent', () => {
    const cards = reviewCardsFromReport(report, 'session-a', new Date('2026-02-01T00:00:00.000Z'))
    expect(cards).toHaveLength(2)
    expect(cards[0].question).toBe('如何处理并发？')
    expect(cards[1].answer).toBe('补充方案取舍依据')
    expect(addReportCards(report, 'session-a')).toBe(2)
    expect(addReportCards(report, 'session-a')).toBe(0)
    expect(readReviewCards()).toHaveLength(2)
  })

  it('returns only due cards in schedule order', () => {
    const later = { ...base, id: 'later', dueAt: '2026-02-03T00:00:00.000Z' }
    const sooner = { ...base, id: 'sooner', dueAt: '2026-02-01T00:00:00.000Z' }
    writeReviewCards([later, sooner])
    expect(dueReviewCards(readReviewCards(), new Date('2026-02-02T00:00:00.000Z')).map(card => card.id)).toEqual(['sooner'])
  })
})
