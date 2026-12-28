// The local Studio owns credentials. Never write API credentials to browser storage.
export function modelSettings(){
  return '<section class="panel form-panel settings-section" id="model-settings"><h2>模型服务</h2>'
    +'<p data-model-status role="status">正在读取本机服务状态…</p>'
    +'<details data-config-detail hidden><summary>更改当前模式</summary>'
    +'<form data-model-form autocomplete="off"><label>模式<select name="mode"><option value="demo">本地规则演示（不调用 API）</option><option value="compatible">兼容 API（使用自己的服务）</option></select></label>'
    +'<div data-api-fields hidden><p class="small muted">启用后，练习时会向你指定的服务发送题目和作答，可能产生费用。密钥不写入浏览器。</p>'
    +'<label>接口地址<input name="base_url" type="url" placeholder="https://你的服务/v1" autocomplete="off"></label>'
    +'<label>协议<select name="wire"><option value="chat">Chat Completions</option><option value="responses">Responses</option></select></label>'
    +'<label>模型名称<input name="model" autocomplete="off" placeholder="服务方给出的模型名"></label>'
    +'<label>Responses 推理等级<select name="reasoning_effort"><option value="">服务默认</option><option>fast</option><option>none</option><option>minimal</option><option>low</option><option>medium</option><option>high</option><option>xhigh</option></select></label>'
    +'<label>本次服务密钥<input name="api_key" type="password" autocomplete="new-password" spellcheck="false"></label></div>'
    +'<button class="button secondary" type="submit">应用当前设置</button></form></details>'
    +'<form data-reauth-form autocomplete="off" hidden><p>仅更换当前接口的密钥，不切换模型、不重发已保存作答。保存后请回到原练习，确认是否重试。</p>'
    +'<label>重新认证密钥<input name="api_key" type="password" autocomplete="new-password" spellcheck="false" required></label>'
    +'<button type="submit" class="button secondary">更新密钥，不重发</button></form></section>';
}
export async function loadModelSettings(host, onApplied=()=>{}){
  const section=host.querySelector('#model-settings'); if(!section)return;
  const detail=section.querySelector('[data-config-detail]'),form=section.querySelector('form');
  const status=section.querySelector('[data-model-status]'),fields=form.elements,button=form.querySelector('button');
  const reauth=section.querySelector('[data-reauth-form]');
  let token='';
  function setFields(){
    const enable=fields.mode.value==='compatible';
    form.querySelector('[data-api-fields]').hidden=!enable;
    for(const key of ['base_url','wire','model','reasoning_effort','api_key'])
      fields[key].disabled=!enable||(key==='reasoning_effort'&&fields.wire.value!=='responses');
    fields.base_url.required=fields.model.required=enable;
    if(!enable)fields.api_key.value='';
  }
  function show(state){
    token=state.token||'';
    fields.mode.value=state.mode==='compatible'?'compatible':'demo';
    fields.base_url.value=state.base_url||'';fields.model.value=state.model||'';
    fields.wire.value=state.wire==='responses'?'responses':'chat';
    fields.reasoning_effort.value=state.reasoning_effort||'';
    fields.api_key.value='';setFields();
    const name=state.mode==='compatible'?'兼容 API'+(state.model?' · '+state.model:''):'本地规则演示（不调用 API）';
    status.textContent='当前：'+name+(state.blocked?'。尚有未结束的练习，请先完成或结束再切换。':'。');
    detail.hidden=!state.enabled||state.blocked||!token;
    reauth.hidden=!state.can_reauthenticate||!token;
    if(!reauth.hidden)status.textContent+=' 认证失败，可以只更新此接口的密钥：'+(state.destination||'当前模型接口')+'。';
  }
  if(!['127.0.0.1','localhost','[::1]'].includes(location.hostname)||!document.documentElement.hasAttribute('data-de-studio')){
    status.textContent='仅支持通过本机启动器配置模型。';return;
  }
  try{
    const resp=await fetch('/x/model-config',{cache:'no-store',credentials:'same-origin'});
    if(!resp.ok)throw new Error();show(await resp.json());
  }catch{status.textContent='当前启动方式未开放网页模型设置。';return}
  reauth.addEventListener('submit',async e=>{
    e.preventDefault();
    const input=reauth.elements.api_key, submit=reauth.querySelector('button');
    if(submit.disabled||!token)return;
    const key=input.value.trim();input.value='';submit.disabled=true;
    try{
      const resp=await fetch('/x/model-config',{method:'POST',credentials:'same-origin',cache:'no-store',
        headers:{'Content-Type':'application/json','X-Config-Token':token},body:JSON.stringify({action:'reauthenticate',api_key:key})});
      const state=await resp.json();
      if(!resp.ok){status.textContent=state.error?.message||'密钥未更改。';return}
      show(state);await onApplied(state);
      if(status.isConnected)status.textContent='密钥已更新。原作答未重发，请返回练习手动重试。';
    }catch{status.textContent='未能确认密钥状态；没有自动重发作答。'}
    finally{submit.disabled=false;}
  });
  form.addEventListener('change',e=>{if(e.target.name==='mode'||e.target.name==='wire')setFields()});
  form.addEventListener('submit',async e=>{
    e.preventDefault();if(button.disabled||!token)return;
    const payload={mode:fields.mode.value};
    if(payload.mode==='compatible'){
      for(const key of ['base_url','wire','model','api_key'])payload[key]=fields[key].value.trim();
      payload.reasoning_effort=fields.wire.value==='responses'?fields.reasoning_effort.value:'';
    }
    fields.api_key.value='';button.disabled=true;
    try{
      const resp=await fetch('/x/model-config',{method:'POST',credentials:'same-origin',cache:'no-store',
        headers:{'Content-Type':'application/json','X-Config-Token':token},body:JSON.stringify(payload)});
      const result=await resp.json();
      if(!resp.ok){status.textContent=resp.status===409?'当前有未结束的练习，未切换。':'设置未应用。请检查地址、模型与密钥，或重新打开设置。';return}
      show(result);detail.open=false;
      await onApplied(result);
    }catch{status.textContent='本机服务暂未响应，无法确认是否应用。请重新打开设置查看。'}
    finally{delete payload.api_key;button.disabled=false;}
  });
}
