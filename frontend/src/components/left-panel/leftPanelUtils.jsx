import React from "react";
import { Box, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";

export const autoResize = (el) => {
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${el.scrollHeight}px`;
};

export const fmtDateTime = (d) => {
  if (!d) return "—";
  const dt = d instanceof Date ? d : new Date(d);
  if (Number.isNaN(dt.getTime())) return "—";
  return new Intl.DateTimeFormat("en-US", {
    month: "2-digit",
    day: "2-digit",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(dt);
};

export const lower = (s) => String(s || "").toLowerCase();

export const sectionHeaderSx = {
  fontWeight: 700,
  fontSize: "0.98rem",
};

export const softCardSx = {
  borderRadius: 3,
  border: "1px solid",
  borderColor: "divider",
  backgroundColor: "#fff",
};

export function SectionTitle({ icon, title, subtitle }) {
  return (
    <Stack direction="row" spacing={1.25} alignItems="center" sx={{ mb: subtitle ? 0.5 : 1 }}>
      <Box
        sx={{
          width: 30,
          height: 30,
          borderRadius: 2,
          display: "grid",
          placeItems: "center",
          bgcolor: alpha("#1976d2", 0.08),
          color: "primary.main",
          flexShrink: 0,
        }}
      >
        {icon}
      </Box>
      <Box sx={{ minWidth: 0 }}>
        <Typography sx={sectionHeaderSx}>{title}</Typography>
        {subtitle ? (
          <Typography variant="body2" color="text.secondary">
            {subtitle}
          </Typography>
        ) : null}
      </Box>
    </Stack>
  );
}

export function AutoTextarea({
  value,
  onChange,
  placeholder = "",
  readOnly = false,
  minRows = 1,
  ...props
}) {
  return (
    <textarea
      value={value ?? ""}
      onChange={(e) => {
        onChange?.(e);
        autoResize(e.target);
      }}
      ref={(el) => {
        if (el) {
          autoResize(el);
          const lineHeight = 20;
          el.style.minHeight = `${Math.max(minRows, 1) * lineHeight + 12}px`;
        }
      }}
      readOnly={readOnly}
      placeholder={placeholder}
      style={{
        width: "100%",
        fontSize: 14,
        fontFamily: "inherit",
        padding: "9px 11px",
        borderRadius: 10,
        border: "1px solid #d0d7de",
        resize: "none",
        overflow: "hidden",
        background: readOnly ? "#fafafa" : "#fff",
        color: "#111827",
        lineHeight: 1.45,
        boxSizing: "border-box",
      }}
      {...props}
    />
  );
}

export const getArrayColumns = (arr) => {
  if (!arr || arr.length === 0) return [];
  const cols = new Set();

  arr.forEach((row) => {
    if (row && typeof row === "object" && !Array.isArray(row)) {
      Object.keys(row).forEach((k) => cols.add(k));
    }
  });

  if (cols.size === 0) return ["Value"];
  return Array.from(cols);
};

export const groupFields = (topFields, arrays) => {
  const meta = [];
  const parties = [];
  const shipping = [];
  const shippingTerms = [];
  const other = [];

  for (const [k, v] of topFields) {
    const kk = lower(k);

    if (
      kk.includes("buyer") ||
      kk.includes("seller") ||
      kk.includes("vendor") ||
      kk.includes("supplier") ||
      kk.includes("requester") ||
      kk.includes("customer")
    ) {
      parties.push([k, v]);
    } else if (
      kk.includes("ship") ||
      kk.includes("bill") ||
      kk.includes("address") ||
      kk.includes("deliver")
    ) {
      shipping.push([k, v]);
    } else if (
      kk.includes("incoterm") ||
      kk.includes("terms") ||
      kk.includes("fob") ||
      kk.includes("freight")
    ) {
      shippingTerms.push([k, v]);
    } else if (
      kk.includes("po") ||
      kk.includes("quote") ||
      kk.includes("date") ||
      kk.includes("currency") ||
      kk.includes("project") ||
      kk.includes("bu") ||
      kk.includes("site") ||
      kk.includes("cost")
    ) {
      meta.push([k, v]);
    } else {
      other.push([k, v]);
    }
  }

  const lineItemArrays = arrays.filter(([name]) => {
    const n = lower(name);
    return n.includes("line") || n.includes("item") || n.includes("parts") || n.includes("lines");
  });

  const lineItemNames = new Set(lineItemArrays.map(([n]) => n));
  const otherArrays = arrays.filter(([name]) => !lineItemNames.has(name));

  return {
    meta,
    parties,
    shipping,
    shippingTerms,
    lineItemArrays,
    other,
    otherArrays,
  };
};