import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { onClaude } from "./claude";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

if ("serviceWorker" in navigator && import.meta.env.PROD && !onClaude) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
