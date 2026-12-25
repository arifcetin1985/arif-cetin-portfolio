const byId=id=>document.getElementById(id);
if(byId('search')){
 const fold=s=>s.toLowerCase().replaceAll('ı','i').normalize('NFD').replace(/[\u0300-\u036f]/g,'');
 const entries=Array.from(document.querySelectorAll('.paper'),p=>[p,fold(p.textContent+' '+p.dataset.words)]);
 function filterPapers(){
  const terms=fold(byId('search').value).trim().split(/\s+/);
  let count=0;
  for(const [p,words] of entries){
   p.hidden=!!(byId('year').value && p.dataset.year!==byId('year').value)||!terms.every(t=>words.includes(t));
   if(!p.hidden)count++;
  }
  byId('count').textContent=count+' / '+entries.length+' makale · articles';
  byId('empty').hidden=count!==0;
 }
 byId('search').oninput=byId('year').onchange=filterPapers;
 byId('clear').onclick=()=>{byId('year').value=byId('search').value='';filterPapers();byId('search').focus()};
 filterPapers();
}
if(byId('copy'))byId('copy').onclick=async()=>{
 try{await navigator.clipboard.writeText(byId('reference').innerText);byId('feedback').textContent=' Kopyalandı / Copied'}
 catch{window.getSelection().selectAllChildren(byId('reference'));byId('feedback').textContent=document.execCommand('copy')?' Kopyalandı / Copied':' Metin seçildi / Text selected'}
};
