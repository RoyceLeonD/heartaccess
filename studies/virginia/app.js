(()=>{
 const act=(control)=>{
   const chart=control.closest('.ha-chart'), key=control.dataset.switch;
   chart.querySelectorAll('button[data-switch]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn===control)));
   chart.querySelectorAll('[data-view]').forEach(panel=>{if(panel.dataset.view===key)panel.hidden=panel.dataset.value!==control.value});
 };
 document.querySelectorAll('button[data-switch]').forEach(b=>b.addEventListener('click',()=>act(b)));
 document.querySelectorAll('select[data-switch]').forEach(b=>b.addEventListener('change',()=>act(b)));
})();
