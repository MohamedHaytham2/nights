const $ = (id) => document.getElementById(id);
let lang = 'en';
let meta = null;
let lastPayload = null;

const T = {
  en: {
    mark: 'Nights',
    sub: 'Cancellation risk for a booking, before the guest arrives',
    source: '119,390 real bookings · trained on 2015–2016 · tested on 2017',
    form_h: 'The booking', drivers_h: 'What drives it',
    note: 'The model was trained on 78,703 bookings from 2015 and 2016 and tested on 40,687 from 2017, which it never saw while training. The score is a probability that this booking ends cancelled, not a judgement about the guest.',
    band_idle: 'Move the booking and the score follows',
    drivers_empty: 'No single field is moving the score much',
    f_hotel: 'Hotel', f_month: 'Arrival month', f_lead: 'Booked ahead, days', f_nights: 'Nights',
    f_guests: 'Guests', f_adr: 'Nightly rate', f_deposit: 'Deposit', f_segment: 'Market segment',
    f_requests: 'Special requests', f_prev: 'Earlier cancellations', f_repeat: 'Returning guest',
    f_auc: 'ROC AUC on 2017', f_prec: 'of the riskiest 10% cancelled', f_lift: 'times the base rate',
    f_nr: 'of "Non Refund" bookings cancel',
    low: 'Likely to hold', mid: 'Worth a check', high: 'Likely to cancel',
    driver: (label, delta, to) => `${label} · ${delta > 0 ? 'lowers' : 'raises'} it to ${to}%`,
    aside: (r) => `Without the deposit column the same booking scores ${r.risk_without_deposit}%, so the model is not riding on that one field.`,
    months: ['January','February','March','April','May','June','July','August','September','October','November','December'],
    labels: { lead_time: 'How far ahead it was booked', deposit_type: 'The deposit type',
      market_segment: 'The market segment', previous_cancellations: 'Earlier cancellations',
      total_of_special_requests: 'Special requests', booking_changes: 'Booking changes',
      customer_type: 'The customer type', adr: 'The nightly rate',
      total_nights: 'The length of stay', arrival_month_num: 'The month',
      stays_in_weekend_nights: 'Weekend nights', stays_in_week_nights: 'Week nights' },
  },
  ar: {
    mark: 'ليالي',
    sub: 'احتمال إلغاء الحجز قبل ما الضيف يوصل',
    source: '١١٩٬٣٩٠ حجز حقيقي · اتدرب على ٢٠١٥–٢٠١٦ · واتاختبر على ٢٠١٧',
    form_h: 'الحجز', drivers_h: 'إيه اللي بيحرّك الرقم',
    note: 'الموديل اتدرب على ٧٨٬٧٠٣ حجز من ٢٠١٥ و٢٠١٦ واتاختبر على ٤٠٬٦٨٧ حجز من ٢٠١٧ ما شافهاش وهو بيتدرب. الرقم احتمال إن الحجز ده يتلغي، مش حكم على الضيف.',
    band_idle: 'غيّر في الحجز والرقم يتغيّر',
    drivers_empty: 'مفيش خانة لوحدها بتغيّر الرقم كتير',
    f_hotel: 'الفندق', f_month: 'شهر الوصول', f_lead: 'اتحجز قبلها بكام يوم', f_nights: 'عدد الليالي',
    f_guests: 'عدد الضيوف', f_adr: 'سعر الليلة', f_deposit: 'العربون', f_segment: 'شريحة السوق',
    f_requests: 'طلبات خاصة', f_prev: 'حجوزات ملغية قبل كده', f_repeat: 'ضيف راجع',
    f_auc: 'ROC AUC على ٢٠١٧', f_prec: 'من أعلى ١٠٪ خطورة اتلغوا', f_lift: 'ضعف المعدل العام',
    f_nr: 'من حجوزات «غير قابل للاسترداد» بتتلغي',
    low: 'غالبًا هيكمل', mid: 'يستاهل مراجعة', high: 'غالبًا هيلغي',
    driver: (label, delta, to) => `${label} · ${delta > 0 ? 'بتنزّله لـ' : 'بتطلّعه لـ'} ${to}%`,
    aside: (r) => `من غير خانة العربون نفس الحجز بياخد ${r.risk_without_deposit}%، يعني الموديل مش متكئ على الخانة دي لوحدها.`,
    months: ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'],
    labels: { lead_time: 'الحجز قبلها بكام يوم', deposit_type: 'نوع العربون',
      market_segment: 'شريحة السوق', previous_cancellations: 'حجوزات ملغية قبل كده',
      total_of_special_requests: 'الطلبات الخاصة', booking_changes: 'تعديلات الحجز',
      customer_type: 'نوع العميل', adr: 'سعر الليلة',
      total_nights: 'مدة الإقامة', arrival_month_num: 'الشهر',
      stays_in_weekend_nights: 'ليالي الويك إند', stays_in_week_nights: 'ليالي الأسبوع' },
  },
};
const t = (k) => T[lang][k];

function fillSelect(node, values, labels) {
  const keep = node.value;
  node.textContent = '';
  values.forEach((v, i) => {
    const o = document.createElement('option');
    o.value = v;
    o.textContent = labels ? labels[i] : v;
    node.append(o);
  });
  if (keep) node.value = keep;
}

async function boot() {
  const res = await fetch('/api/meta');
  meta = await res.json();
  const r = meta.results;
  $('f_auc').textContent = r.roc_auc.toFixed(3);
  $('f_prec').textContent = r.top10_precision_pct + '%';
  $('f_lift').textContent = r.lift + '×';
  $('f_nr').textContent = r.non_refund_cancel_pct + '%';
  paintOptions();
  score();
}

function paintOptions() {
  const o = meta.options;
  fillSelect($('hotel'), o.hotel);
  fillSelect($('month'), o.months, t('months'));
  fillSelect($('deposit_type'), o.deposit_type);
  fillSelect($('market_segment'), o.market_segment);
  if (!lang) return;
}

function payload() {
  const nights = Number($('nights').value) || 1;
  return {
    hotel: $('hotel').value,
    month: meta.options.months[Number($('month').selectedIndex)],
    lead_time: Number($('lead_time').value) || 0,
    week_nights: nights,
    weekend_nights: 0,
    adults: Number($('guests').value) || 1,
    adr: Number($('adr').value) || 0,
    deposit_type: $('deposit_type').value,
    market_segment: $('market_segment').value,
    special_requests: Number($('special_requests').value) || 0,
    previous_cancellations: Number($('previous_cancellations').value) || 0,
    repeated: $('repeated').checked,
  };
}

async function score() {
  const body = payload();
  lastPayload = body;
  const res = await fetch('/api/score', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const out = await res.json();
  paint(out);
}

function paint(out) {
  const risk = out.risk;
  $('risk').textContent = Math.round(risk);
  const arc = $('arc');
  const len = 276;
  arc.style.strokeDashoffset = String(len - (len * Math.min(100, risk)) / 100);
  arc.style.stroke = risk >= 65 ? '#E2683F' : risk >= 35 ? '#E0A15C' : '#5FB08A';
  const band = $('band');
  band.textContent = risk >= 65 ? t('high') : risk >= 35 ? t('mid') : t('low');
  band.className = 'band ' + (risk >= 65 ? 'high' : risk >= 35 ? 'mid' : 'low');

  const list = $('drivers');
  list.textContent = '';
  if (!out.drivers.length) {
    const li = document.createElement('li');
    li.className = 'empty';
    li.textContent = t('drivers_empty');
    list.append(li);
  } else {
    out.drivers.forEach((d) => {
      const li = document.createElement('li');
      const name = document.createElement('b');
      name.textContent = T[lang].labels[d.key] || d.key;
      const val = document.createElement('span');
      val.textContent = t('driver')(T[lang].labels[d.key] || d.key, d.delta, Math.round(d.moved * 100)).split(' · ')[1];
      li.append(name, val);
      list.append(li);
    });
  }
  $('aside').textContent = t('aside')(out);
}

function applyLang(next) {
  lang = next;
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  document.querySelectorAll('.langs button').forEach((b) => b.classList.toggle('on', b.dataset.lang === lang));
  document.querySelectorAll('[data-i18n]').forEach((n) => {
    const k = n.dataset.i18n;
    if (typeof T[lang][k] === 'string') n.textContent = T[lang][k];
  });
  if (meta) {
    paintOptions();
    score();
  }
}

document.querySelectorAll('.langs button').forEach((b) => b.addEventListener('click', () => applyLang(b.dataset.lang)));
document.querySelectorAll('input, select').forEach((n) => n.addEventListener('input', () => { clearTimeout(window.__t); window.__t = setTimeout(score, 120); }));
boot();
