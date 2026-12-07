import { SiteFooter } from "./layout/SiteFooter";
import wordmark from "../assets/langan-logo.png";
import type { ReactNode } from "react";
import { BinaryBackdrop } from "./home/BinaryRibbons";
export function AuthLayout({ children }: { children: ReactNode }) {
  return <div className="auth-layout">
    <BinaryBackdrop />
    <header className="auth-header">
      <div className="auth-identity">
        <img className="langan-wordmark" src={wordmark} alt="Langan" />

      </div>
      <nav aria-label="Authentication">
        <a href="#/login">Log in</a>
        <a href="#/register">Create account</a>
      </nav>
    </header>
    <main className="auth-screen">
      {children}</main>
    <SiteFooter />
  </div>;
}
