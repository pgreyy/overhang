"""StaleBanner: shown when the last complete snapshot is more than STALE_H hours old.
Rendered at build time, and re-checked in the browser so it still appears if builds stop."""
from .fmt import icon


def StaleBanner(stale, stale_h):
    hidden = "" if stale else " hidden"
    return (f'<div class="banner" id="stale" role="status"{hidden}>{icon("fa-clock")}<span>Data is stale: the last '
            f'complete snapshot is more than {stale_h} hours old. Numbers below may no longer hold.</span></div>')


def stale_script(stale_h):
    return f"""<script>
(function(){{var s=document.querySelector('[data-complete-at]'),b=document.getElementById('stale');
if(!s||!b)return;var t=Date.parse(s.dataset.completeAt);
if(!t||Date.now()-t>{stale_h}*3600*1000)b.hidden=false;}})();
</script>"""
