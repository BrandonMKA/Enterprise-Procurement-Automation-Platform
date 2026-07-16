import React from 'react';

export default function SplitPane({ left, right }) {
  return (
    <div className="split-pane">
      <div className="left-pane">
        {left}
      </div>

      {/* IMPORTANT: allow right side to shrink properly */}
      <div className="right-pane-shell">
        {right}
      </div>
    </div>
  );
}