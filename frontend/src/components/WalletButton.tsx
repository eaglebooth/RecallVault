"use client";
import { WalletCards } from "lucide-react";
import { useEffect, useState } from "react";
import { connectWallet } from "@/lib/genlayer";
import { shortAddress } from "@/lib/types";
export function WalletButton() {
  const [account, setAccount] = useState("");
  useEffect(() => { window.ethereum?.request({ method: "eth_accounts", params: [] }).then((v) => setAccount((v as string[])[0] || "")).catch(() => undefined); }, []);
  async function connect() { const r = await connectWallet(); if (r.success) setAccount(String(r.data)); }
  return <button className="wallet" onClick={connect}><WalletCards size={17}/>{account ? shortAddress(account) : "Connect wallet"}</button>;
}
