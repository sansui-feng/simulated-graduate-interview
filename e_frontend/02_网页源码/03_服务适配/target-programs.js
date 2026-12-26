export const campusPrograms = {
  tsinghua: { defaultPhoto: '01', programs: [
    ['五道口 MF', '02'], ['经管 MF', '01'], ['经管 MiM', '01'], ['清华–哥大 MSBA', '01'], ['深圳 FinTech', '03']
  ] },
  pku: { defaultPhoto: '04', programs: [
    ['光华 MF', '04'], ['光华 BA', '04'], ['光华 MiM', '04'], ['经院 MF', '05'], ['汇丰 MF', '06']
  ] },
  fudan: { defaultPhoto: '07', programs: [
    ['管院 MIF', '07'], ['管院 QFFE', '07'], ['管院 GMiF', '07'], ['国际金融学院 EMF', '09'], ['经院 MF', '08']
  ] },
  sjtu: { defaultPhoto: '10', programs: [
    ['高金 MF-General', '11'], ['高金 MF-FinTech', '11'], ['安泰 MF', '10'], ['安泰 MPAcc', '10'], ['安泰应用经济学', '10']
  ] },
  ruc: { defaultPhoto: '12', programs: [
    ['财金 MF', '12'], ['财金 FinTech', '12'], ['商学院 MPAcc', '13'], ['商学院 MIB', '13'], ['国际金融学院 MF', '14']
  ] },
  sysu: { defaultPhoto: '15', programs: [
    ['岭院 MF', '15']
  ] }
};

export function programsFor(school) {
  return Object.hasOwn(campusPrograms, school) ? campusPrograms[school].programs : [];
}

export function campusPhotoFor(school, project) {
  if (!Object.hasOwn(campusPrograms, school)) return '';
  const campus = campusPrograms[school];
  return campus.programs.find(([name]) => name === project)?.[1] ?? campus.defaultPhoto;
}

export function migrateTarget(settings) {
  const { target, targetProgram, theme } = settings;
  const legacyLingnan = target === '中山大学岭南学院' || target === '中大岭南';
  return {
    ...settings,
    target: legacyLingnan ? '中山大学' : target,
    targetProgram: typeof targetProgram === 'string' ? targetProgram : legacyLingnan ? '岭院 MF' : '',
    theme: theme === 'lingnan' ? 'sysu' : theme
  };
}
