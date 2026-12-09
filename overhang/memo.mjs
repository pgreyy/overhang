// Send one Memo-program transaction on Solana devnet. No packages needed (Node 18+).
// Usage: node memo.mjs KEYPAIR_JSON "memo text"
// Prints one JSON line: {"signature": "...", "slot": N} or {"error": "..."}.
import { readFileSync } from "node:fs";
import { createPrivateKey, sign } from "node:crypto";

const RPC = process.env.OVERHANG_DEVNET_RPC || "https://api.devnet.solana.com";
const MEMO_PROGRAM = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr";
const B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

function b58encode(bytes) {
  let n = 0n;
  for (const b of bytes) n = n * 256n + BigInt(b);
  let s = "";
  while (n > 0n) { s = B58[Number(n % 58n)] + s; n /= 58n; }
  for (const b of bytes) { if (b === 0) s = "1" + s; else break; }
  return s;
}
function b58decode(str) {
  let n = 0n;
  for (const c of str) n = n * 58n + BigInt(B58.indexOf(c));
  const out = [];
  while (n > 0n) { out.unshift(Number(n % 256n)); n /= 256n; }
  for (const c of str) { if (c === "1") out.unshift(0); else break; }
  return Uint8Array.from(out);
}
function shortvec(len) {
  const out = [];
  do { let b = len & 0x7f; len >>= 7; if (len) b |= 0x80; out.push(b); } while (len);
  return out;
}
async function rpc(method, params) {
  const r = await fetch(RPC, { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) });
  const j = await r.json();
  if (j.error) throw new Error(`${method}: ${j.error.message}`);
  return j.result;
}

async function main() {
  const [keyFile, text] = process.argv.slice(2);
  const kp = Uint8Array.from(JSON.parse(readFileSync(keyFile, "utf8")));
  const seed = kp.slice(0, 32), pub = kp.slice(32, 64);
  const key = createPrivateKey({ key: Buffer.concat([Buffer.from("302e020100300506032b657004220420", "hex"),
    Buffer.from(seed)]), format: "der", type: "pkcs8" });
  const data = Buffer.from(text, "utf8");
  if (data.length > 500) throw new Error("memo too long");
  const { value } = await rpc("getLatestBlockhash", [{ commitment: "finalized" }]);
  const msg = Buffer.from([
    1, 0, 1,                                   // 1 signer, 0 read-only signed, 1 read-only unsigned
    ...shortvec(2), ...pub, ...b58decode(MEMO_PROGRAM),
    ...b58decode(value.blockhash),
    ...shortvec(1), 1, ...shortvec(0), ...shortvec(data.length), ...data,
  ]);
  const sig = sign(null, msg, key);
  const tx = Buffer.concat([Buffer.from(shortvec(1)), sig, msg]);
  const signature = await rpc("sendTransaction", [tx.toString("base64"), { encoding: "base64" }]);
  for (let i = 0; i < 40; i++) {
    await new Promise((r) => setTimeout(r, 1500));
    const st = (await rpc("getSignatureStatuses", [[signature]])).value[0];
    if (st && st.err) throw new Error("transaction failed: " + JSON.stringify(st.err));
    if (st && (st.confirmationStatus === "confirmed" || st.confirmationStatus === "finalized")) {
      let block_time = null;
      try { block_time = await rpc("getBlockTime", [st.slot]); } catch (e) { block_time = null; }
      console.log(JSON.stringify({ signature, slot: st.slot, block_time, signer: b58encode(pub) }));
      return;
    }
  }
  throw new Error("not confirmed in 60 s: " + signature);
}
main().catch((e) => { console.log(JSON.stringify({ error: String(e.message || e) })); process.exit(1); });
