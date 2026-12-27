import { preferred } from '../00_页面/interview-track.js';
import {offsetWeek,scheduleWeek,slotOccurrence,validateSchedule} from './study-schedule.js';
export function bindHttpPlanner({api,local,save,request,refresh}) {
  function run(key){
    const pid=local('slot:'+key,null),r=pid&&api.get(pid);if(!r)return null;
    const g=r.groupId&&api.getGroup(r.groupId);
    if(g){const last=g.records.at(-1);return {done:g.completed.length===g.size,ended:!!g.endedAt,route:g.endedAt?'group-review/'+g.id:(last.stage==='complete'?'review/':'session/')+last.id}}
    const done=r.stage==='complete';return {done,ended:done||r.stage==='abandoned',route:done?'review/'+pid:r.stage==='abandoned'?'growth':'session/'+pid};
  }
  function overview(schedule, now, run) {
    if (!schedule?.slots.length) return null;
    const { zone, slots } = schedule;
    const { week, today } = scheduleWeek(now, zone);
    const current = slots.map(slot => {
      const occurrence = slotOccurrence(slot, week, zone);
      return { ...occurrence, run: run(occurrence.key) };
    });
    const completed = current.filter(item => item.run?.done).length;
    const candidates = current.map(item => {
      if (item.run && !item.run.ended) return { ...item, route: item.run.route };
      if (item.date < today || item.run?.ended) return slotOccurrence(item, offsetWeek(week, 1), zone);
      return { ...item };
    });
    const next = candidates.sort((a, b) => Number(Boolean(b.route)) - Number(Boolean(a.route)) || a.start - b.start)[0];
    const due = current.filter(item => item.reminder && !item.run && item.start <= now &&
      now - item.start < 2 * 60 * 60 * 1000).sort((a, b) => a.start - b.start);
    return { zone, next, due, completed, total: slots.length };
  }


  return {
    getScheduleOverview:(time=Date.now())=>overview(api.getSettings().schedule,time,run),
    saveSchedule(slots,zone){validateSchedule(slots,zone);const pref=api.getSettings(),prev=pref.schedule;
      const next=slots.map(s=>{const old=prev?.slots.find(o=>o.id===s.id);
        const changed=old&&(['weekday','time','questionCount','reminder'].some(k=>old[k]!==s[k])||prev.zone!==zone);
        return {...s,sequence:(old?.sequence??0)+Number(!!changed)};});return api.saveSettings({schedule:{slots:next,zone},weekly:next.length}).schedule;},
    async startPlanned(id,week,now=Date.now()){
      await refresh();const key=id+'@'+week;const old=run(key);if(old)return old.route;
      const schedule=api.getSettings().schedule,slot=schedule?.slots.find(s=>s.id===id);if(!slot)throw Error('这个时段已调整。');
      const cur=scheduleWeek(now,schedule.zone).week;if(![cur,offsetWeek(cur,1)].includes(week))throw Error('这个时段已过期。');
      // Stable key survives double-tap / a lost creation response and parallel tabs.
      const mastered=api.getMastered();
      const x=await request('/x/sessions',{client_request_id:'plan-'+id+'-'+week,practice_mode:'random',interview_track:preferred(),questionCount:slot.questionCount,...(mastered.length?{excludeIds:mastered}:{})});
      save('slot:'+key,x.id);await refresh();return run(key).route;
    }
  };
}
