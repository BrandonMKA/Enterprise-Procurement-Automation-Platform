import React from "react";
import { SectionTitle } from "./leftPanelUtils.jsx";

export default function SectionHeader({ icon, title, subtitle }) {
  return <SectionTitle icon={icon} title={title} subtitle={subtitle} />;
}