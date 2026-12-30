SpeakSmart.api('/api/progress').then(d=>{
 const items=[['Conversations',d.total_conversations,'fa-comments'],['Messages',d.total_messages,'fa-paper-plane'],['Grammar mistakes',d.grammar_mistakes,'fa-spell-check'],['Vocabulary words',d.vocabulary_words,'fa-book'],['Streak',d.streak,'fa-fire'],['Completion',d.completion_percent+'%','fa-chart-line']];
 document.getElementById('statsRow').innerHTML=items.map(x=>`<div class="col-md-4"><div class="stat-card"><i class="fa-solid ${x[2]}"></i><strong>${x[1]}</strong><span>${x[0]}</span></div></div>`).join('');
 document.getElementById('streakNumber').textContent=d.streak;
});
