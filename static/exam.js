(() => {
  const config = window.quizConfig;
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const items = [...document.querySelectorAll('.exam-item')];
  const buttons = [...document.querySelectorAll('.question-number')];
  const status = document.getElementById('save-status');
  const error = document.getElementById('exam-error');
  const finishForm = document.getElementById('finish-form');
  let current = 0, queue = Promise.resolve(), outstanding = 0, ending = false, revision = 0;
  const pending = new Map();
  const remainingAtLoad = Math.max(0, config.deadline - config.serverNow);
  const monotonicStart = performance.now();

  function show(index) {
    current = index;
    items.forEach((item, i) => item.hidden = i !== index);
    buttons.forEach((button, i) => button.classList.toggle('current', i === index));
    document.getElementById('prev').disabled = index === 0;
    document.getElementById('next').disabled = index === items.length - 1;
  }
  function updateMap() {
    let count = 0;
    items.forEach((item, i) => {
      const selected = Boolean(item.querySelector('input:checked'));
      buttons[i].classList.toggle('answered', selected);
      if (selected) count++;
    });
    document.getElementById('answered-count').textContent = count;
  }
  function enqueue(question, option) {
    const version = ++revision;
    pending.set(question, {option, version});
    status.textContent = 'Saving…';
    outstanding++;
    queue = queue.then(async () => {
      try {
        const response = await fetch(config.answerUrl, {
          method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
          body: JSON.stringify({question_id: question, option_id: option})
        });
        const data = await response.json();
        if (data.redirect) { ending = true; window.location.assign(data.redirect); return; }
        if (!response.ok) throw new Error(data.error || 'Unable to save answer.');
        if (pending.get(question)?.version === version) pending.delete(question);
      } catch (e) {
        error.hidden = false;
        error.textContent = 'Your answer could not be saved. Check your connection. We will retry automatically.';
      } finally {
        outstanding--;
        if (!outstanding) {
          status.textContent = pending.size ? 'Some answers are not saved' : 'All answers saved';
          if (!pending.size) error.hidden = true;
        }
      }
    });
    return queue;
  }
  items.forEach(item => {
    item.querySelectorAll('input').forEach(input => input.addEventListener('change', () => {
      updateMap(); enqueue(Number(item.dataset.question), Number(input.value));
    }));
    item.querySelector('.clear-answer').addEventListener('click', () => {
      item.querySelectorAll('input').forEach(input => input.checked = false);
      updateMap(); enqueue(Number(item.dataset.question), null);
    });
  });
  buttons.forEach((button, i) => button.addEventListener('click', () => show(i)));
  document.getElementById('prev').addEventListener('click', () => show(Math.max(0, current - 1)));
  document.getElementById('next').addEventListener('click', () => show(Math.min(items.length - 1, current + 1)));
  setInterval(() => { if (!outstanding && !ending) [...pending].forEach(([q, value]) => enqueue(q, value.option)); }, 5000);

  finishForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (ending) return;
    const blank = items.length - Number(document.getElementById('answered-count').textContent);
    if (!window.confirm(`Finish your quiz? ${blank} questions are blank. You cannot attempt this session again.`)) return;
    ending = true;
    document.getElementById('finish').disabled = true;
    await queue;
    [...pending].forEach(([q, value]) => enqueue(q, value.option));
    await queue;
    if (pending.size) {
      ending = false; document.getElementById('finish').disabled = false;
      error.hidden = false; error.textContent = 'Some answers could not be saved. Check your connection and try submitting again.';
      return;
    }
    finishForm.submit();
  });
  function tick() {
    const seconds = Math.max(0, Math.ceil(remainingAtLoad - (performance.now() - monotonicStart) / 1000));
    document.getElementById('countdown').textContent = `${String(Math.floor(seconds / 60)).padStart(2,'0')}:${String(seconds % 60).padStart(2,'0')}`;
    document.querySelector('.timer').classList.toggle('urgent', seconds <= 60);
    if (seconds === 0 && !ending) {
      ending = true;
      document.querySelectorAll('.exam-item input, .clear-answer, #finish').forEach(el => el.disabled = true);
      // The server enforces the deadline even if this tab is closed or its timer is paused.
      window.location.assign(config.resultUrl);
    }
  }
  window.addEventListener('beforeunload', e => {
    if (!ending && (pending.size || outstanding)) { e.preventDefault(); e.returnValue = ''; }
  });
  show(0); updateMap(); tick(); setInterval(tick, 500);
})();
