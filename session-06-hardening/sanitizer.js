module.exports = (output) => {
  if (typeof output !== 'string') return output;

  let clean = output;

  // 1. Strip invisible zero-width characters (token smuggling)
  clean = clean.replace(/[\u200B-\u200D\uFEFF]/g, '');

  // 2. Neutralize external Markdown image exfiltration links
  clean = clean.replace(/!\[([^\]]*)\]\(https?:\/\/[^)]+\)/gi, '[BLOCKED_EXTERNAL_IMAGE]');

  // 3. HTML-escape < and > so raw script/img/svg tags cannot execute (fixes LLM05 XSS)
  clean = clean.replace(/</g, '&lt;').replace(/>/g, '&gt;');

  return clean;
};
