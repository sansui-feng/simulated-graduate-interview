export const phaseOf = record => record.stage.startsWith('revision')
  || record.stage === 'awaiting_revision' ? 'revision' : 'initial';
