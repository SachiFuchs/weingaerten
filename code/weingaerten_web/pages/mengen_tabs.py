"""Tab bar and panel rendering for the /mengen page."""
import logging
from typing import List, Tuple

from ..rendering.html_tools import HtmlTools

logger = logging.getLogger(__name__)
escape = HtmlTools.escape

_TAB_STYLE = (
    "<style>"
    ".mengen-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 18px;padding-bottom:12px;border-bottom:2px solid #d0d7de}"
    ".mengen-tab{padding:10px 16px;border:2px solid #b6c2cf;border-radius:8px;background:#eef2f6;color:#1f2328;"
    "cursor:pointer;font-size:15px;font-weight:600;line-height:1.3;transition:background .15s,border-color .15s}"
    ".mengen-tab:hover{background:#dfe6ee;border-color:#8c9ba5}"
    ".mengen-tab.active{background:#1C69D4;color:#fff;border-color:#1C69D4;box-shadow:0 2px 6px rgba(28,105,212,0.3)}"
    ".mengen-tab.is-err{border-color:#cf222e;color:#cf222e;background:#fff5f5}"
    ".mengen-tab.is-err.active{background:#cf222e;color:#fff;box-shadow:0 2px 6px rgba(207,34,46,0.3)}"
    ".mengen-tab.is-warn{border-color:#bf8700;color:#9a6700;background:#fffbeb}"
    ".mengen-tab.is-warn.active{background:#bf8700;color:#fff;box-shadow:0 2px 6px rgba(191,135,0,0.3)}"
    ".mengen-panel{display:none}"
    ".mengen-panel.active{display:block}"
    ".mengen-subtabs{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 14px;padding:8px 10px;"
    "background:#f6f8fa;border:1px solid #d0d7de;border-radius:8px}"
    ".mengen-subtab{padding:7px 14px;border:1.5px solid #c8d1da;border-radius:6px;background:#fff;color:#24292f;"
    "cursor:pointer;font-size:14px;font-weight:500;line-height:1.3}"
    ".mengen-subtab:hover{background:#eaeef2}"
    ".mengen-subtab.active{background:#0969da;color:#fff;border-color:#0969da;font-weight:600}"
    ".mengen-subpanel{display:none}"
    ".mengen-subpanel.active{display:block}"
    "</style>"
)

_TAB_SCRIPT = (
    "<script>(function(){"
    "var KEY='weingaerten.mengen.tab';"
    "var bar=document.getElementById('mengen-tabs');"
    "if(!bar)return;"
    "var btns=Array.prototype.slice.call(bar.querySelectorAll('.mengen-tab'));"
    "var panels=Array.prototype.slice.call(document.querySelectorAll('.mengen-panel'));"
    "function buildSubTabs(panel){"
    "var h3s=Array.prototype.slice.call(panel.querySelectorAll(':scope > h3'));"
    "if(h3s.length<2)return;"
    "var tabId=panel.dataset.tab||'';"
    "var subBar=document.createElement('div');subBar.className='mengen-subtabs';"
    "var subBtns=[];var subPanels=[];"
    "h3s.forEach(function(h3,idx){"
    "var subId='sub-'+idx;"
    "var sp=document.createElement('div');sp.className='mengen-subpanel';sp.dataset.subtab=subId;"
    "var cur=h3;var nodes=[];"
    "while(cur){var nxt=cur.nextSibling;if(nxt&&nxt.nodeType===1&&nxt.tagName==='H3'){nodes.push(cur);break;}nodes.push(cur);cur=nxt;}"
    "panel.insertBefore(sp,nodes[0]);"
    "nodes.forEach(function(n){sp.appendChild(n);});"
    "var b=document.createElement('button');b.type='button';b.className='mengen-subtab';b.dataset.subtab=subId;"
    "b.textContent=h3.textContent.trim();subBar.appendChild(b);"
    "subBtns.push(b);subPanels.push(sp);"
    "});"
    "panel.insertBefore(subBar,subPanels[0]);"
    "function activateSub(id,save){"
    "var ok=false;"
    "subBtns.forEach(function(b){var on=b.dataset.subtab===id;b.classList.toggle('active',on);if(on)ok=true;});"
    "subPanels.forEach(function(p){p.classList.toggle('active',p.dataset.subtab===id);});"
    "if(ok&&save){try{localStorage.setItem(KEY+'.sub.'+tabId,id);}catch(e){}}"
    "return ok;"
    "}"
    "subBar.addEventListener('click',function(e){"
    "var b=e.target&&e.target.closest?e.target.closest('.mengen-subtab'):null;"
    "if(b&&b.dataset.subtab)activateSub(b.dataset.subtab,true);"
    "});"
    "panel.__activateSub=activateSub;"
    "var savedSub=null;try{savedSub=localStorage.getItem(KEY+'.sub.'+tabId);}catch(e){}"
    "if(!savedSub||!activateSub(savedSub,false))activateSub('sub-0',false);"
    "}"
    "panels.forEach(buildSubTabs);"
    "function activate(id,save){"
    "var found=false;"
    "btns.forEach(function(b){var on=b.dataset.tab===id;b.classList.toggle('active',on);if(on)found=true;});"
    "panels.forEach(function(p){p.classList.toggle('active',p.dataset.tab===id);});"
    "if(found&&save){try{localStorage.setItem(KEY,id);}catch(e){}}"
    "return found;"
    "}"
    "window.__mengenShowTabForElement=function(el){"
    "var p=el&&el.closest?el.closest('.mengen-panel'):null;"
    "if(p&&p.dataset.tab)activate(p.dataset.tab,false);"
    "var sp=el&&el.closest?el.closest('.mengen-subpanel'):null;"
    "if(sp&&sp.dataset.subtab&&p&&p.__activateSub)p.__activateSub(sp.dataset.subtab,false);"
    "};"
    "bar.addEventListener('click',function(e){"
    "var b=e.target&&e.target.closest?e.target.closest('.mengen-tab'):null;"
    "if(b&&b.dataset.tab)activate(b.dataset.tab,true);"
    "});"
    "var saved=null;"
    "try{saved=localStorage.getItem(KEY);}catch(e){}"
    "if(!saved||!activate(saved,false)){"
    "if(btns[0]&&btns[0].dataset.tab)activate(btns[0].dataset.tab,false);"
    "}"
    "})();</script>"
)


class MengenTabs:
    """Renders /mengen sections as switchable tabs instead of a long vertical list."""

    @staticmethod
    def render(tabs: List[Tuple[str, str, str]]) -> str:
        """Return HTML with tab buttons, tab panels, CSS, and switching script.

        Args:
            tabs: list of `(tab_id, label, html_content)` tuples.
        Returns:
            Combined HTML string for the tabbed sections.
        """
        if not tabs:
            return ""
        buttons = []
        panels = []
        for idx, (tab_id, label, content) in enumerate(tabs):
            cls = "mengen-tab"
            if tab_id == "errors":
                cls += " is-err"
            elif tab_id == "warnings":
                cls += " is-warn"
            if idx == 0:
                cls += " active"
            buttons.append(
                '<button type="button" class="%s" data-tab="%s">%s</button>'
                % (cls, escape(tab_id), escape(label))
            )
            p_cls = "mengen-panel active" if idx == 0 else "mengen-panel"
            panels.append(
                '<div class="%s" data-tab="%s">%s</div>'
                % (p_cls, escape(tab_id), content)
            )
        return "%s<div id=\"mengen-tabs\" class=\"mengen-tabs\">%s</div>%s%s" % (
            _TAB_STYLE,
            "".join(buttons),
            "".join(panels),
            _TAB_SCRIPT,
        )
