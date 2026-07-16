import React from "react";
import {
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Box,
  Typography,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { SectionTitle, softCardSx } from "./leftPanelUtils.jsx";

export default function FieldGroupAccordion({
  title,
  subtitle,
  icon,
  rows,
  renderRow,
  defaultExpanded = true,
  emptyText = "No fields in this section.",
}) {
  return (
    <Accordion
      defaultExpanded={defaultExpanded}
      disableGutters
      elevation={0}
      sx={{
        ...softCardSx,
        "&:before": { display: "none" },
      }}
    >
      <AccordionSummary
        expandIcon={<ExpandMoreIcon />}
        sx={{
          px: 1.5,
          minHeight: 60,
          "& .MuiAccordionSummary-content": { my: 1 },
        }}
      >
        <SectionTitle icon={icon} title={title} subtitle={subtitle} />
      </AccordionSummary>

      <AccordionDetails sx={{ px: 1.5, pb: 1.5, pt: 0 }}>
        {rows.length ? (
          rows.map(([k, v]) => renderRow(k, v))
        ) : (
          <Box
            sx={{
              p: 1.5,
              borderRadius: 2,
              border: "1px dashed",
              borderColor: "divider",
              bgcolor: "#fafafa",
            }}
          >
            <Typography variant="body2" color="text.secondary">
              {emptyText}
            </Typography>
          </Box>
        )}
      </AccordionDetails>
    </Accordion>
  );
}