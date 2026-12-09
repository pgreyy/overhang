"""StressScenario: an illustrative sizing box with labelled inputs and its assumptions listed.
Dashed border so it is never mistaken for live data."""
import json
from ..levels import NO_DEPTH_USD, price
from .fmt import E

ASSUMPTIONS = """<ul class="assume">
<li>The margin is used up after a price move of 1 divided by leverage. Real exchanges liquidate earlier, using
maintenance margin, fees, funding and their own mark price. Exchange margin rules are not modelled.</li>
<li>Spot depth only, taken from the latest complete snapshot and held fixed. Books refill and move.</li>
<li>Depth beyond 2% is a straight-line scale of the 2% figure. Real books are not straight lines.</li>
<li>All counted venues are hit at once. One trader cannot do that, so this overstates reachable depth.</li>
<li>Futures order books and liquidation engines are not modelled.</li>
</ul>"""

STRESS_JS = """<script>
(function(){
  var f=document.getElementById('pos'); if(!f) return;
  var D=JSON.parse(f.dataset.depth);
  function money(x){var a=Math.abs(x);return a>=1e6?'$'+(x/1e6).toFixed(2)+'M':a>=1e3?'$'+(x/1e3).toFixed(1)+'K':'$'+x.toFixed(0);}
  function run(){
    var size=parseFloat(f.size.value)||0, lev=parseFloat(f.lev.value)||1, longSide=f.side.value==='long';
    var move=1/lev, depth=longSide?D.down:D.up, core=longSide?D.core_down:D.core_up;
    var px=D.price?D.price*(longSide?1-move:1+move):null;
    var out=document.getElementById('posout');
    if(!depth||depth<D.min){out.innerHTML='<p>No visible spot depth on the side against this position, so no scenario.</p>';return;}
    var reach=depth*(move/0.02), own=0.02*size/depth;
    out.innerHTML='<p>Under the assumptions below, a '+(longSide?'fall':'rise')+' of <b>'+(move*100).toFixed(1)+'%</b>'+
      (px?' (to about $'+px.toPrecision(4)+')':'')+' would use up the margin of this position.</p>'+
      '<p>In the latest complete snapshot, '+money(depth)+' of spot '+(longSide?'selling':'buying')+' moved the price 2% '+(longSide?'down':'up')+
      ' across all counted venues ('+money(core)+' on core venues). Scaled in a straight line, that is about <b>'+money(reach)+'</b> to reach that price.</p>'+
      '<p>Closing this position in spot, '+money(size)+' against '+money(depth)+' is roughly a '+(own*100).toFixed(2)+'% move on its own, on the same assumptions.</p>';
  }
  f.addEventListener('input',run); run();
})();
</script>"""


def StressScenario(r):
    depth = {"up": r.get("depth_up_usd") or 0, "down": r.get("depth_down_usd") or 0,
             "core_up": r.get("core_up_usd") or 0, "core_down": r.get("core_down_usd") or 0,
             "price": price(r), "min": NO_DEPTH_USD}
    return f"""<section class="stress"><h2>Illustrative stress scenario</h2>
<p class="muted small">A sizing illustration, not a liquidation calculator and not live data.</p>
<form id="pos" class="stress-form" data-depth='{E(json.dumps(depth))}' onsubmit="return false">
<div class="field"><label for="pos-size">Position size, USD</label><input id="pos-size" name="size" type="number" inputmode="decimal" min="0" step="100" value="10000"></div>
<div class="field"><label for="pos-lev">Leverage</label><input id="pos-lev" name="lev" type="number" inputmode="decimal" min="1" max="200" step="1" value="10"></div>
<div class="field"><label for="pos-side">Direction</label><select id="pos-side" name="side"><option value="long">Long</option><option value="short">Short</option></select></div>
</form>
<div id="posout" class="stress-out" aria-live="polite"><p>Turn on scripts to use the scenario.</p></div>
<h3>Assumptions</h3>{ASSUMPTIONS}</section>"""
