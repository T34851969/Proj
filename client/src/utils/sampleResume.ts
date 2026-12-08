/** 示例简历数据(public/resumeData.json):模板缩略图与后台预览用,只加载一次 */
let pending: Promise<unknown> | null = null;

export function loadSampleResume(): Promise<unknown> {
  if (!pending) {
    pending = fetch('/resumeData.json')
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);
  }
  return pending;
}
