// Abre a página num navegador sem tela e confere que ela carrega e mostra o catálogo.
// Uso: node testar_pagina.js caminho/do/index.html
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const arq = path.resolve(process.argv[2] || 'index.html');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const erros = [];
  page.on('pageerror', e => erros.push(e.message));
  let ok = false, motivo = '';
  try {
    await page.goto('file://' + arq);
    await page.waitForSelector('#list article', { timeout: 90000 });
    const kpis = await page.$$eval('#kpis > *', els => els.map(e => e.innerText.replace(/\s+/g, ' ').trim()));
    const nums = kpis.map(k => parseInt(k.replace(/\./g, ''), 10));
    const cartoes = await page.$$eval('#list article', e => e.length);
    const carimbo = await page.$eval('.stamp', e => e.innerText.replace(/\s+/g, ' '));
    console.log('    resumo:', kpis.join(' | '));
    console.log('    carimbo:', carimbo, '| cartões:', cartoes);
    if (kpis.length !== 4 || nums.some(n => !(n > 0))) motivo = 'resumo vazio ou inválido';
    else if (cartoes < 1) motivo = 'nenhum pacote listado';
    else if (!/Consulta de \d{2}\/\d{2}\/\d{4}/.test(carimbo)) motivo = 'carimbo de data ausente';
    else if (erros.length) motivo = 'erro de JavaScript: ' + erros[0];
    else {
      // a busca precisa funcionar
      await page.fill('#q', 'a');
      await page.waitForTimeout(1500);
      if (erros.length) motivo = 'erro de JavaScript na busca: ' + erros[0];
      else ok = true;
    }
  } catch (e) {
    motivo = 'a página não abriu: ' + e.message.split('\n')[0];
  }
  await browser.close();
  if (!ok) { console.error('ERRO: ' + motivo + '. Nada foi alterado.'); process.exit(1); }
  console.log('    página ok.');
})();
