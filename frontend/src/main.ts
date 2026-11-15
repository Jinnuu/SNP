import 'bootstrap/dist/css/bootstrap.min.css';
import Alert from 'bootstrap/js/dist/alert';
import './ui.css';
import {initGuide} from './guide';
// The Civic layout is the sole supported workspace. Legacy selection is
// normalized by the synchronous boot script before the first paint.
const root=document.documentElement;
root.dataset.snpMode='civic';
const menuButton=document.querySelector<HTMLButtonElement>('#snp-nav-toggle');
const navigation=document.querySelector<HTMLElement>('#snp-navigation');
function closeMenu(){root.dataset.mobileNav='false';menuButton?.setAttribute('aria-expanded','false');}
menuButton?.addEventListener('click',()=>{const open=root.dataset.mobileNav!=='true';root.dataset.mobileNav=String(open);menuButton.setAttribute('aria-expanded',String(open));});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&root.dataset.mobileNav==='true'){closeMenu();menuButton?.focus();}});
navigation?.addEventListener('click',event=>{if((event.target as Element).closest('a'))closeMenu();});
const path=window.location.pathname;
document.querySelectorAll<HTMLAnchorElement>('.snp-navigation a').forEach(link=>{
 if(new URL(link.href).pathname===path){link.setAttribute('aria-current','page');link.closest('details')?.setAttribute('open','');}
});
const groups=document.querySelectorAll<HTMLDetailsElement>('.snp-nav details');
if(!document.querySelector('.snp-nav details[open]'))groups[0]?.setAttribute('open','');
const workspace=document.querySelector<HTMLElement>('#snp-workspace');
const heading=workspace?.querySelector<HTMLElement>('h1');
const locationLabel=document.querySelector<HTMLElement>('#snp-current-page');
if(locationLabel)locationLabel.textContent=heading?.textContent?.trim()||document.title.split('|')[0].trim();
if(workspace){
 workspace.querySelectorAll<HTMLElement>('table').forEach((table,index)=>{
  if(table.parentElement?.closest('table')||table.parentElement?.classList.contains('snp-table-frame'))return;
  const frame=document.createElement('div');frame.className='snp-table-frame';frame.tabIndex=0;
  frame.setAttribute('role','region');frame.setAttribute('aria-label',`${heading?.textContent?.trim()||'업무'} 표 ${index+1} 가로 스크롤`);
  table.before(frame);frame.append(table);
 });
 workspace.querySelectorAll<HTMLElement>('.errorlist').forEach(error=>error.setAttribute('role','alert'));

}
// Keep Bootstrap's existing dismissible feedback without a remote CDN dependency.
document.querySelectorAll<HTMLElement>('.alert[data-dismissible],.alert-dismissible').forEach(element=>Alert.getOrCreateInstance(element));
export {};

// Signup identity changes presentation only; the server validates every field.
const supplierFields=document.querySelector<HTMLDetailsElement>('.fresh-supplier-fields');
const signupTypes=document.querySelectorAll<HTMLInputElement>('input[name=signup_type]');
if(supplierFields&&signupTypes.length){
 const updateSignup=()=>{const supplier=Array.from(signupTypes).some(input=>input.checked&&input.value==='SUPPLIER');supplierFields.open=supplier;};
 signupTypes.forEach(input=>input.addEventListener('change',updateSignup));updateSignup();
}

initGuide();
