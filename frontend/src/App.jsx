import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import WelcomePage from "./pages/WelcomePage.jsx";
import ReviewerPage from "./pages/ReviewerPage.jsx";
import OpenOldQuotePage from "./pages/OpenOldQuotePage.jsx";
import TrackingPage from "./pages/TrackingPage.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<WelcomePage />} />
      <Route path="/reviewer" element={<ReviewerPage />} />
      <Route path="/open" element={<OpenOldQuotePage />} />
      <Route path="/tracking" element={<TrackingPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}