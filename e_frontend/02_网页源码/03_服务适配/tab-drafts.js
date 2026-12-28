// Keep a draft in this tab across reloads, while still giving a fresh tab the latest
// shared draft. Read/merge each phase independently; a stale tab must not delete it.
export function tabDrafts(key, sharedRead, sharedWrite, tab=globalThis.sessionStorage) {
  const id = pid => key()+':draft:'+pid;
  function own(pid) {
    try {return JSON.parse(tab?.getItem(id(pid))||'{}')}catch{return {}}
  }
  function read(pid){return {...sharedRead(pid),...own(pid)}}
  function write(pid,phase,text) {
    sharedWrite(pid,{...sharedRead(pid),[phase]:text});
    // Session storage is isolated between tabs and survives a reload.
    tab?.setItem(id(pid),JSON.stringify({...own(pid),[phase]:text}));
    return read(pid);
  }
  function submitted(pid,phase,text){
    const shared=sharedRead(pid), mine=own(pid);
    // Only consume a value that is exactly the submitted answer. Never delete
    // another tab's different draft or silently claim it was submitted.
    if(shared[phase]===text){delete shared[phase];sharedWrite(pid,shared)}
    if(mine[phase]===text){delete mine[phase];tab?.setItem(id(pid),JSON.stringify(mine))}
    return read(pid)
  }
  return {read,write,submitted}
}
