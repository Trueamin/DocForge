(function () {
  'use strict';
  const I18N = {
    en: {
      subtitle: 'Zero-dependency Document Converter Bot & Studio · Trueaminm',
      src_title: 'Source Document', out_title: 'Converted Output',
      btn_sample: 'Load Sample', btn_convert: 'Convert', btn_download: 'Download',
      footer_note: '100% local conversion · Zero external CDNs'
    },
    fa: {
      subtitle: 'ربات و استودیو تبدیل اسناد بدون وابستگی · Trueaminm',
      src_title: 'سند مبدا', out_title: 'خروجی تبدیل‌شده',
      btn_sample: 'بارگذاری نمونه', btn_convert: 'تبدیل', btn_download: 'دانلود',
      footer_note: 'تبدیل کاملاً محلی · بدون CDN خارجی'
    }
  };
  let lang = localStorage.getItem('df_lang') || 'en';
  let lastName = 'document.html';
  let lastMime = 'text/html';
  const $ = id => document.getElementById(id);

  function applyTheme(t) {
    document.documentElement.setAttribute('data-theme', t);
    localStorage.setItem('df_theme', t);
    document.querySelectorAll('.swatch').forEach(b => b.classList.toggle('active', b.dataset.t === t));
  }
  function applyLang(l) {
    lang = l === 'fa' ? 'fa' : 'en';
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
    localStorage.setItem('df_lang', lang);
    $('langBtn').textContent = lang === 'fa' ? 'EN' : 'فا';
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const k = el.getAttribute('data-i18n');
      if (I18N[lang][k]) el.textContent = I18N[lang][k];
    });
  }
  async function runConvert() {
    const res = await fetch('/api/convert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        content: $('srcText').value,
        source_format: $('srcFmt').value,
        target_format: $('dstFmt').value,
        filename: 'document.' + ($('srcFmt').value || 'md')
      })
    });
    const d = await res.json();
    if (!d.ok) { $('outText').value = d.error || 'Error'; return; }
    $('outText').value = d.content;
    $('srcMeta').textContent = d.source_format.toUpperCase() + ' · ' + d.bytes_in + ' B';
    $('outMeta').textContent = d.target_format.toUpperCase() + ' · ' + d.bytes_out + ' B';
    lastName = d.filename;
    lastMime = d.mime_type;
  }
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.swatch').forEach(b => b.addEventListener('click', () => applyTheme(b.dataset.t)));
    $('langBtn').addEventListener('click', () => applyLang(lang === 'en' ? 'fa' : 'en'));
    $('convertBtn').addEventListener('click', runConvert);
    $('dstFmt').addEventListener('change', runConvert);
    $('loadSampleBtn').addEventListener('click', () => {
      $('srcFmt').value = 'csv';
      $('dstFmt').value = 'json';
      $('srcText').value = 'name,role,city\nAmin,Engineer,Tabriz\nSara,Designer,Berlin\n';
      runConvert();
    });
    $('downloadBtn').addEventListener('click', () => {
      const blob = new Blob([$('outText').value], { type: lastMime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url; a.download = lastName;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    applyTheme(localStorage.getItem('df_theme') || 'matrix');
    applyLang(lang);
    runConvert().catch(() => {});
  });
})();
