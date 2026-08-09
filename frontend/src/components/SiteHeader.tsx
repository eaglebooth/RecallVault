"use client";
import Link from "next/link";
import { ExternalLink, ShieldCheck } from "lucide-react";
import { configuredAddress, explorerUrl } from "@/lib/genlayer";
import { WalletButton } from "./WalletButton";
export function SiteHeader() { const address = configuredAddress(); return <header className="site-header"><Link className="brand" href="/"><span><ShieldCheck size={19}/></span>RecallVault</Link><nav><Link href="/#recalls">Recall board</Link><Link href="/#how">How it works</Link><Link href="/desk">Action desk</Link><Link href="/contract">Contract</Link></nav><div className="head-actions">{address ? <a className="icon-link" href={explorerUrl(address)} target="_blank" title="Open contract in Explorer"><ExternalLink size={17}/></a> : null}<WalletButton/></div></header>; }
