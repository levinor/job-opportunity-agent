import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { JobDetail } from "./pages/JobDetail";
import { Learning } from "./pages/Learning";
import { Offers } from "./pages/Offers";
import { Pipeline } from "./pages/Pipeline";
import { Profile } from "./pages/Profile";
import { Rankings } from "./pages/Rankings";
import { Settings, SettingsGeneral } from "./pages/Settings";
import { SettingsAI } from "./pages/SettingsAI";
import { SettingsDiagnostics } from "./pages/SettingsDiagnostics";
import { StatsProvider } from "./stats";
import { SyncProvider } from "./syncStatus";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <SyncProvider>
      <StatsProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="rankings" element={<Rankings />} />
            <Route path="jobs/:jobId" element={<JobDetail />} />
            <Route path="pipeline" element={<Pipeline />} />
            <Route path="offers" element={<Offers />} />
            <Route path="learning" element={<Learning />} />
            <Route path="profile" element={<Profile />} />
            <Route path="settings" element={<Settings />}>
              <Route index element={<SettingsGeneral />} />
              <Route path="ai" element={<SettingsAI />} />
              <Route path="diagnostics" element={<SettingsDiagnostics />} />
            </Route>
            <Route path="*" element={<Dashboard />} />
          </Route>
        </Routes>
      </StatsProvider>
      </SyncProvider>
    </BrowserRouter>
  </StrictMode>,
);
