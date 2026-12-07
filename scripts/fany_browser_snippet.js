// FANYチケットの検索結果を、ユーザーPCの内蔵ブラウザで読み取るための処理。
//
// 使い方（Claudeが実行する）:
//   1. 内蔵ブラウザで https://ticket.fany.lol/search/event?keywords=&from=&to=&prefectures=23&genre=30&search_type=form を開く
//   2. このファイルの中身をそのページで実行する（JavaScript実行ツール）
//   3. 返ってきたJSON文字列を data/fany_manual.json に保存し、
//      python scripts/import_fany_manual.py を実行する
//
// 画面の「もっと見る」ボタンと同じ search/event_more を、人の操作程度の
// 間隔(1.5秒)で読む。FANYはクラウドからの自動取得を拒否しているため、
// 実行は週1回程度にとどめ、頻度を上げないこと(2026-12-07決定)。
// 販売状況の判定(update_events.sales_status)に使う一般発売(区分00)の
// 情報だけを残し、無い場合は先行の最初の1件を残してファイルを小さくする。
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const prefs = ['21', '23', '24']; // 岐阜・愛知・三重
  const out = {};
  const log = [];
  for (const code of prefs) {
    out[code] = [];
    for (let off = 0; off < 300; off += 10) {
      const url = `/search/event_more?keywords=&from=&to=&prefectures=${code}&genre=30&search_type=form&offset=${off}`;
      const r = await fetch(url, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
      log.push(`${code}:${off}:${r.status}`);
      if (!r.ok) throw new Error(`FANY ${code} offset ${off}: HTTP ${r.status}`);
      const page = (await r.json()).performances || [];
      for (const p of page) {
        const sales = (p.performance_sales || []).map(s => ({
          limited_order_class: s.limited_order_class,
          display_sales_status: s.display_sales_status,
          destination_url: s.destination_url,
        }));
        const general = sales.filter(s => s.limited_order_class === '00');
        out[code].push({
          name: p.name,
          performance_date: String(p.performance_date || '').slice(0, 10),
          venue_name: p.venue_name,
          performance_sales: general.length ? general : sales.slice(0, 1),
        });
      }
      if (page.length < 10) break;
      await sleep(1500);
    }
    await sleep(1500);
  }
  const d = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
  return JSON.stringify({
    fetched_at: d,
    note: 'FANYチケットはGitHub Actions(クラウド)からの取得を拒否(HTTP 403)しているため、ユーザーのPCのブラウザで検索結果(愛知23/岐阜21/三重24・ジャンル30)を読み取って保存したもの。scripts/import_fany_manual.py で events.json に反映する。',
    counts: Object.fromEntries(Object.entries(out).map(([k, v]) => [k, v.length])),
    performances: out,
  });
})()
