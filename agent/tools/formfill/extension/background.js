// Hands the current job's pack to our own content script. Web pages cannot reach this.
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (sender.id !== chrome.runtime.id || !msg || msg.want !== 'pack') return;
  fetch(chrome.runtime.getURL('data/job.json'), { cache: 'no-store' }).then(r => r.json())
    .then(d => reply(msg.full ? d : { job: { id: d.job.id, company: d.job.company, title: d.job.title } }), () => reply(null));
  return true;
});
// For employer sites outside the list: the toolbar button loads the filler on that one tab.
chrome.action.onClicked.addListener(tab => chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, files: ['fill-engine.js', 'panel.js'] }));
