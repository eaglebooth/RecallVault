"use client";
import Link from "next/link";
import { ArrowRight, RefreshCw, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { parseContractJson, readContract } from "@/lib/genlayer";
import type { Pool, VaultState } from "@/lib/types";
export function LiveBoard() {
  const [query, setQuery] = useState(""); const [pools, setPools] = useState<Pool[]>([]); const [state, setState] = useState<VaultState | null>(null); const [message, setMessage] = useState("Reading deployed registry...");
  const sync = useCallback(async () => { const r = await readContract("get_state"); if (!r.success) { setMessage(r.error || "Contract unavailable."); return; } const next = parseContractJson<VaultState>(r.data); if (!next) { setMessage("State response could not be decoded."); return; } setState(next); const rows: Pool[] = []; for (let id = 0; id < Math.min(Number(next.pool_count), 24); id += 1) { const p = await readContract("get_pool", [id]); const item = parseContractJson<Pool>(p.data); if (item?.product) rows.push(item); } setPools(rows); setMessage(rows.length ? "Live registry synced." : "No recall pools have been opened yet."); }, []);
  useEffect(() => { const timer = window.setTimeout(sync, 0); return () => window.clearTimeout(timer); }, [sync]);
  const filtered = pools.filter((p) => `${p.product} ${p.model_rule}`.toLowerCase().includes(query.toLowerCase()));
  return <section className="board" id="recalls"><div className="board-head"><div><span className="eyebrow">Live recall registry</span><h2>Find a remedy that is already funded.</h2></div><button className="round-button" onClick={sync} title="Refresh contract state"><RefreshCw size={18}/></button></div><label className="searchbox"><Search size={20}/><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search product or affected model"/><span>{state?.pool_count || "0"} notices</span></label><div className="pool-list">{filtered.map((p) => <Link href={`/desk?mode=claim&pool=${p.id}`} className="pool-row" key={p.id}><span className="pool-index">{String(Number(p.id) + 1).padStart(2, "0")}</span><span><strong>{p.product}</strong><small>{p.model_rule}</small></span><span className={`status ${p.status.toLowerCase()}`}>{p.status.replaceAll("_", " ")}</span><span className="pool-money">{p.available} wei available</span><ArrowRight size={19}/></Link>)}{!filtered.length ? <div className="empty"><strong>{message}</strong><p>Manufacturers can publish the first funded notice from the action desk.</p></div> : null}</div></section>;
}
