import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

// Renders the root React Component ('App') into the DOM container element with ID 'root'.
// StrictMode enables extra runtime checks and warnings in development mode.
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);

