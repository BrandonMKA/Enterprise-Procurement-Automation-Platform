export function buildOutlookWebHref({ subject = "", body = "" } = {}) {
  const q = [];

  if (subject !== "") q.push(`subject=${encodeURIComponent(subject)}`);
  if (body !== "") q.push(`body=${encodeURIComponent(body)}`);

  const qs = q.length ? `?${q.join("&")}` : "";

  return `https://outlook.office.com/mail/deeplink/compose${qs}`;
}