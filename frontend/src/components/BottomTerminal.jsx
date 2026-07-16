import React from "react";
import {
  Box,
  Typography,
  Stack,
  IconButton,
  Button,
  TextField,
  Tooltip,
  Chip,
  alpha,
  Alert,
} from "@mui/material";
import ExpandLessRoundedIcon from "@mui/icons-material/ExpandLessRounded";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import ContentCopyRoundedIcon from "@mui/icons-material/ContentCopyRounded";
import SaveRoundedIcon from "@mui/icons-material/SaveRounded";
import TerminalRoundedIcon from "@mui/icons-material/TerminalRounded";
import MailOutlineRoundedIcon from "@mui/icons-material/MailOutlineRounded";
import LaunchRoundedIcon from "@mui/icons-material/LaunchRounded";

export default function BottomTerminal({
  open,
  collapsed,
  title,
  status,
  lines,
  mode = "terminal",
  emailSubject,
  emailBody,
  onEmailSubjectChange,
  onEmailBodyChange,
  onCopyEmail,
  onSaveEmail,
  onOpenInMailApp,
  composeHint,
  onDismissComposeHint,
  onToggleCollapse,
  onClose,
}) {
  if (!open) return null;

  const statusColor =
    status === "error"
      ? "error"
      : status === "running"
      ? "info"
      : status === "done"
      ? "success"
      : "default";

  return (
    <Box
      sx={{
        position: "relative",
        borderTop: "1px solid",
        borderColor: "divider",
        backgroundColor: "#fff",
        height: collapsed ? 56 : 360,
        transition: "height 0.2s ease",
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
        flexShrink: 0,
      }}
    >
      <Box
        sx={{
          px: 2,
          py: 1,
          borderBottom: "1px solid",
          borderColor: "divider",
          backgroundColor: alpha("#1976d2", 0.03),
          flexShrink: 0,
        }}
      >
        <Stack direction="row" alignItems="center" justifyContent="space-between">
          <Stack direction="row" spacing={1.5} alignItems="center">
            {mode === "email" ? (
              <MailOutlineRoundedIcon sx={{ fontSize: 18 }} />
            ) : (
              <TerminalRoundedIcon sx={{ fontSize: 18 }} />
            )}

            <Typography sx={{ fontWeight: 700 }}>{title}</Typography>

            <Chip
              size="small"
              label={status}
              color={statusColor}
              variant="outlined"
              sx={{ textTransform: "capitalize", fontWeight: 700 }}
            />
          </Stack>

          <Stack direction="row" spacing={0.5}>
            <Tooltip title={collapsed ? "Expand" : "Collapse"}>
              <IconButton size="small" onClick={onToggleCollapse}>
                {collapsed ? <ExpandLessRoundedIcon /> : <ExpandMoreRoundedIcon />}
              </IconButton>
            </Tooltip>

            <Tooltip title="Close">
              <IconButton size="small" onClick={onClose}>
                <CloseRoundedIcon />
              </IconButton>
            </Tooltip>
          </Stack>
        </Stack>
      </Box>

      {!collapsed && (
        <Box
          sx={{
            flex: 1,
            minHeight: 0,
            overflow: "hidden",
            display: "flex",
            flexDirection: "column",
          }}
        >
          {mode === "email" ? (
            <Box
              sx={{
                p: 2,
                display: "flex",
                flexDirection: "column",
                gap: 1.5,
                flex: 1,
                minHeight: 0,
              }}
            >
              <TextField
                label="Subject"
                size="small"
                value={emailSubject}
                onChange={(e) => onEmailSubjectChange(e.target.value)}
                fullWidth
              />

              <Box
                sx={{
                  flex: 1,
                  minHeight: 0,
                  display: "flex",
                  flexDirection: "column",
                }}
              >
                <Typography
                  variant="caption"
                  sx={{
                    color: "text.secondary",
                    mb: 0.75,
                    fontWeight: 700,
                    px: 0.25,
                  }}
                >
                  Email Body
                </Typography>

                <Box
                  sx={{
                    flex: 1,
                    minHeight: 0,
                    border: "1px solid",
                    borderColor: "divider",
                    borderRadius: 2,
                    overflow: "hidden",
                    backgroundColor: "#fff",
                  }}
                >
                  <Box
                    component="textarea"
                    value={emailBody}
                    onChange={(e) => onEmailBodyChange(e.target.value)}
                    sx={{
                      width: "100%",
                      height: "100%",
                      minHeight: 0,
                      border: "none",
                      outline: "none",
                      resize: "none",
                      overflow: "auto",
                      p: 1.5,
                      font: "inherit",
                      fontSize: 14,
                      lineHeight: 1.5,
                      color: "text.primary",
                      backgroundColor: "transparent",
                      boxSizing: "border-box",
                    }}
                  />
                </Box>
              </Box>

              {composeHint ? (
                <Alert severity="info" onClose={onDismissComposeHint} sx={{ py: 0.25 }}>
                  {composeHint}
                </Alert>
              ) : null}

              <Stack
                direction="row"
                spacing={1}
                justifyContent="flex-end"
                flexShrink={0}
                flexWrap="wrap"
                useFlexGap
              >
                <Tooltip title="Opens your default Windows mail app with subject and body. Set Outlook as the default mail app to use Outlook.">
                  <span>
                    <Button
                      variant="outlined"
                      startIcon={<LaunchRoundedIcon />}
                      onClick={onOpenInMailApp}
                      disabled={!onOpenInMailApp || (!emailSubject?.trim() && !emailBody?.trim())}
                    >
                      Open in Outlook
                    </Button>
                  </span>
                </Tooltip>

                <Button
                  variant="outlined"
                  startIcon={<ContentCopyRoundedIcon />}
                  onClick={onCopyEmail}
                >
                  Copy
                </Button>

                <Button
                  variant="contained"
                  startIcon={<SaveRoundedIcon />}
                  onClick={onSaveEmail}
                >
                  Save
                </Button>
              </Stack>
            </Box>
          ) : (
            <Box
              sx={{
                p: 2,
                fontFamily: "monospace",
                fontSize: 13,
                overflowY: "auto",
                backgroundColor: "#fafafa",
                flex: 1,
                minHeight: 0,
              }}
            >
              {lines && lines.length > 0 ? (
                lines.map((line, idx) => (
                  <Typography
                    key={idx}
                    sx={{
                      fontFamily: "monospace",
                      fontSize: 13,
                      whiteSpace: "pre-wrap",
                      mb: 0.5,
                    }}
                  >
                    {line}
                  </Typography>
                ))
              ) : (
                <Typography color="text.secondary">No logs yet.</Typography>
              )}
            </Box>
          )}
        </Box>
      )}
    </Box>
  );
}