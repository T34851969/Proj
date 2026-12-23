import { it, expect } from 'vitest'
import { parseInterviewSse } from '../src/api/interview'

function stream(text: string) {
  return new ReadableStream<Uint8Array>({start(controller) {
    for (const byte of new TextEncoder().encode(text)) controller.enqueue(Uint8Array.of(byte))
    controller.close()
  }})
}
const prefix = 'event: decision\r\ndata:{"action":"follow_up"}\r\n\r\nevent: delta\ndata: {"text":"追问"}\n\n'
it('跨字节分片重组中文与事件', async () => {
  const result: string[] = []
  await parseInterviewSse(stream(prefix + 'event: done\ndata: {"turnId":"a"}\n\n'), e =>
    result.push(e.type === 'delta' ? e.data.text : e.type))
  expect(result).toEqual(['decision','追问','done'])
})
it('拒绝缺失 done 的异常中断', async () => {
  await expect(parseInterviewSse(stream(prefix), () => {})).rejects.toThrow('中断')
})
