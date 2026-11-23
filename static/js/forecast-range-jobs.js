/* AI cells refresh independently: never replace form values or confirm counts. */
document.addEventListener('DOMContentLoaded', () => {
  const range = document.getElementById('smart-date-range');
  if (range && range.dataset.canPredict === '1') {
    range.addEventListener('submit', async event => {
      const selected = new URLSearchParams(new FormData(range));
      if (!selected.getAll('days').length) return;
      event.preventDefault();
      const submit = range.querySelector('[type=submit]');
      submit.disabled = true;
      try {
        const response = await fetch(range.dataset.forecastUrl, {
          method: 'POST', credentials: 'same-origin', headers: {
            'X-CSRFToken': range.dataset.csrf,
            'Content-Type': 'application/x-www-form-urlencoded'
          }, body: selected.toString()
        });
        if (!response.ok) throw new Error('queue-unavailable');
      } catch (_) {
        alert('자동 예측 요청을 처리하지 못했습니다. 식단 조회는 계속합니다. 날짜별 예측 또는 기간 예측 재시도를 이용하세요.');
      }
      // Registration is an explicit CSRF-protected action. The following GET is read-only.
      window.location.assign(range.action.split('?')[0] + '?' + selected.toString());
    });
  }

  const panel = document.getElementById('forecast-range-panel');
  if (!panel) return;
  const button = document.getElementById('queue-range-forecast');
  const message = document.getElementById('forecast-range-status');
  const params = new URLSearchParams(panel.dataset.params);
  let timer;
  async function refresh(method = 'GET') {
    try {
      const response = await fetch(panel.dataset.url + (method === 'GET' ? '?' + params.toString() : ''), {
        method, credentials: 'same-origin', headers: method === 'POST' ? {
          'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
          'Content-Type': 'application/x-www-form-urlencoded'
        } : {}, body: method === 'POST' ? params.toString() : undefined
      });
      if (!response.ok) throw new Error('request-failed');
      const result = await response.json();
      let pending = 0, failed = 0;
      result.rows.forEach(row => {
        if (row.status === 'QUEUED') pending++;
        if (row.status === 'FAILED') failed++;
        const value = document.getElementById('ai-value-' + row.plan_id);
        if (value) value.textContent = row.predicted_count === null ?
          ({QUEUED:'예측 대기',FAILED:'실패 · 날짜별 예측에서 확인',NOT_QUEUED:'미생성'}[row.status] || '미생성') : String(row.predicted_count);
        const input = document.querySelector('[name="final_' + row.plan_id + '"]');
        if (input) input.dataset.aiCount = row.predicted_count === null ? '' : String(row.predicted_count);
      });
      message.textContent = `예측 대기 ${pending}건 · 실패 ${failed}건. 최종 인원은 자동 변경되지 않습니다.` +
        (pending ? ' 대기가 지속되면 예측 worker 실행 상태를 확인하세요.' : '');
      clearTimeout(timer);
      if (pending && document.visibilityState === 'visible') timer = setTimeout(() => refresh(), 5000);
    } catch (_) {
      message.textContent = '예측 상태를 가져오지 못했습니다. 입력한 최종 인원은 유지됩니다. 다시 시도하거나 날짜별 예측을 이용하세요.';
    } finally { button.disabled = false; }
  }
  button.addEventListener('click', () => { button.disabled = true; message.textContent = '예측 작업을 요청하고 있습니다.'; refresh('POST'); });
  refresh(); // Read-only; visiting the page never starts inference.
});
