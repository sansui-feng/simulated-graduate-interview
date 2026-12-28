// Local browser notifications improve UX; the backend under its service lock remains authoritative.
const signalKey='jingwei-studio:model-revision';

export function bindModelRevisionGate({app,service,render,pause}){
  let dialog=null,localLoad=0;
  function changed(){
    if(dialog?.isConnected)return;
    ++localLoad;service.pauseForConfig();pause();
    const rec=location.hash.startsWith('#/session/')?service.get(location.hash.split('/')[2]):null;
    const text=app.querySelector('#answer-text')?.value||rec?.drafts?.revision||rec?.drafts?.initial||'';
    dialog=document.createElement('dialog');
    dialog.setAttribute('aria-label','重新确认模型配置');
    dialog.innerHTML='<h2>模型设置已改变</h2><p>已暂停操作。读取新设置不会提交或重发你的作答。请在页面上核对模式、模型和服务地址后，再决定是否继续。</p>'+
      (text?'<label>原草稿（仅本机，可先复制）<textarea readonly rows="4"></textarea></label>':'')+
      '<p role="status"></p><button class="button primary" type="button">重新载入配置，不发送作答</button>';
    if(text)dialog.querySelector('textarea').value=text;
    document.body.append(dialog);
    dialog.addEventListener('cancel',e=>e.preventDefault());
    const button=dialog.querySelector('button');
    button.addEventListener('click',async()=>{
      button.disabled=true;dialog.querySelector('[role=status]').textContent='正在读取题库与练习记录…';
      try{
        await service.bootstrap();
        // Do not call enter/recover: that could restart automatic mock-audio submission.
        app.inert=false;render();dialog.close();dialog.remove();dialog=null;
      }catch{dialog.querySelector('[role=status]').textContent='读取失败或配置再次改变。请重试。';}
      finally{button.disabled=false;}
    });
    app.inert=true;dialog.showModal();
  }
  async function applied(state){
    const attempt=++localLoad;
    try{localStorage.setItem(signalKey,state.model_revision);}catch{/* server still checks every write */}
    app.inert=true;
    try{
      await service.refreshCoach();
      if(attempt!==localLoad)return;
      const route=location.hash;render();
      if(route.startsWith('#/settings')){
        const notice=document.createElement('p');notice.setAttribute('role','status');
        notice.textContent='配置已更新，已载入此模式的练习记录；没有重发任何作答。';
        app.querySelector('#model-settings')?.prepend(notice);
      }
    }catch{if(attempt===localLoad)changed();}
    finally{if(!dialog)app.inert=false;}
  }
  window.addEventListener('jw-model-changed',changed);
  window.addEventListener('storage',e=>{
    if(e.key===signalKey && e.newValue && service.modelRevision() && e.newValue!==service.modelRevision())changed();
  });
  return {applied,changed};
}
