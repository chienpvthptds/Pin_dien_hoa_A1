# -*- coding: utf-8 -*-
"""
Ngân hàng câu hỏi & bộ chấm điểm phía máy chủ cho Hoạt động 4 (Phiếu học tập số 4)
Bài: Cấu tạo và nguyên tắc hoạt động của Pin điện hóa – Hóa học 12 (GDPT 2018)
"""

import copy
import re

REFERENCE_DATA = [
    "E°(Al<sup>3+</sup>/Al) = −1,676 V",
    "E°(Zn<sup>2+</sup>/Zn) = −0,762 V",
    "E°(Fe<sup>2+</sup>/Fe) = −0,440 V",
    "E°(2H<sup>+</sup>/H<sub>2</sub>) = 0,000 V",
    "E°(Cu<sup>2+</sup>/Cu) = +0,340 V",
    "E°(Ag<sup>+</sup>/Ag) = +0,799 V",
    "M: Al = 27; Zn = 65; Cu = 64; Ag = 108",
    "Hằng số Faraday: F = 96 500 C/mol",
]

QUIZ_DATA = {
    "part1": [
        {
            "id": "p1_c1",
            "label": "Câu 1",
            "short": "I.1",
            "level": "Nhận biết",
            "prompt": "Trong pin điện hóa Zn – Cu hoạt động, tại anode (cực âm) xảy ra quá trình nào sau đây?",
            "options": [
                {"key": "A", "html": "Cu → Cu<sup>2+</sup> + 2e"},
                {"key": "B", "html": "Zn → Zn<sup>2+</sup> + 2e"},
                {"key": "C", "html": "Cu<sup>2+</sup> + 2e → Cu"},
                {"key": "D", "html": "Zn<sup>2+</sup> + 2e → Zn"},
            ],
            "answer": "B",
            "explain": "Vì E°(Zn<sup>2+</sup>/Zn) = −0,762 V &lt; E°(Cu<sup>2+</sup>/Cu) = +0,340 V nên thanh Zn là cực âm (anode). Theo quy tắc <b>An–O</b> (Anode – Oxi hóa), tại anode xảy ra quá trình oxi hóa Zn: <b>Zn → Zn<sup>2+</sup> + 2e</b>.",
        },
        {
            "id": "p1_c2",
            "label": "Câu 2",
            "short": "I.2",
            "level": "Nhận biết",
            "prompt": "Trong một pin Galvani tạo bởi hai cặp Fe<sup>2+</sup>/Fe và Ag<sup>+</sup>/Ag, chiều di chuyển của electron ở mạch ngoài là",
            "options": [
                {"key": "A", "html": "từ điện cực Fe sang điện cực Ag."},
                {"key": "B", "html": "từ điện cực Ag sang điện cực Fe."},
                {"key": "C", "html": "từ dung dịch Fe<sup>2+</sup> sang dung dịch Ag<sup>+</sup>."},
                {"key": "D", "html": "từ cầu muối sang điện cực Fe."},
            ],
            "answer": "A",
            "explain": "Ta có E°(Fe<sup>2+</sup>/Fe) = −0,440 V &lt; E°(Ag<sup>+</sup>/Ag) = +0,799 V → Fe là anode (−), Ag là cathode (+). Ở mạch ngoài, electron di chuyển từ cực âm sang cực dương: <b>từ điện cực Fe sang điện cực Ag</b>.",
        },
        {
            "id": "p1_c3",
            "label": "Câu 3",
            "short": "I.3",
            "level": "Thông hiểu",
            "prompt": "Sức điện động chuẩn của pin điện hóa Zn – Cu có giá trị là",
            "options": [
                {"key": "A", "html": "0,422 V."},
                {"key": "B", "html": "−1,102 V."},
                {"key": "C", "html": "1,102 V."},
                {"key": "D", "html": "0,762 V."},
            ],
            "answer": "C",
            "explain": "E°<sub>pin</sub> = E°<sub>cathode</sub> − E°<sub>anode</sub> = +0,340 − (−0,762) = <b>1,102 V</b>. <i>(Lưu ý đóng ngoặc số âm để không nhầm thành 0,340 − 0,762 = −0,422 V!)</i>",
        },
        {
            "id": "p1_c4",
            "label": "Câu 4",
            "short": "I.4",
            "level": "Thông hiểu",
            "prompt": "Phát biểu nào sau đây <b>không đúng</b> về pin điện hóa?",
            "options": [
                {"key": "A", "html": "Pin điện hóa chuyển hóa trực tiếp hóa năng thành điện năng."},
                {"key": "B", "html": "Kim loại có giá trị thế điện cực chuẩn nhỏ hơn đóng vai trò là cực âm (anode)."},
                {"key": "C", "html": "Tại cực dương (cathode) luôn xảy ra quá trình khử."},
                {"key": "D", "html": "Trong quá trình pin Galvani hoạt động, khối lượng điện cực anode tăng dần."},
            ],
            "answer": "D",
            "explain": "Phát biểu <b>D sai</b>: Tại anode xảy ra quá trình oxi hóa kim loại tan thành ion vào dung dịch (M → M<sup>n+</sup> + ne), nên khối lượng thanh anode <b>giảm dần</b> (không phải tăng dần).",
        },
    ],
    "part2": [
        {
            "id": "p2_c1",
            "label": "Câu 1",
            "short": "II.1",
            "level": "Đúng / Sai",
            "prompt": "Một nhóm HS lắp pin từ quả chanh tươi bằng thanh Zn và thanh Cu, nối đồng hồ vạn năng đo suất điện động rồi mắc nối tiếp 3 quả chanh để thắp sáng đèn LED.",
            "items": [
                {
                    "key": "a",
                    "html": "a) Thanh Zn đóng vai trò là cực âm (anode) và thanh Cu đóng vai trò là cực dương (cathode).",
                    "answer": True,
                    "explain": "<b>Đúng.</b> Zn hoạt động hóa học mạnh hơn Cu (E° nhỏ hơn) nên Zn là anode (−), Cu là cathode (+).",
                },
                {
                    "key": "b",
                    "html": "b) Tại cực dương xảy ra quá trình khử ion Cu<sup>2+</sup> thành kim loại Cu bám trên thanh đồng.",
                    "answer": False,
                    "explain": "<b>Sai.</b> Trong dịch quả chanh không có Cu<sup>2+</sup>; tại cực dương (Cu) xảy ra quá trình khử ion H<sup>+</sup> của acid hữu cơ tạo khí H<sub>2</sub>: 2H<sup>+</sup> + 2e → H<sub>2</sub>.",
                },
                {
                    "key": "c",
                    "html": "c) Electron di chuyển qua dây dẫn mạch ngoài từ thanh Zn sang thanh Cu làm đèn LED phát sáng.",
                    "answer": True,
                    "explain": "<b>Đúng.</b> Ở mạch ngoài, electron chạy từ cực âm (Zn) sang cực dương (Cu), tạo dòng điện thắp sáng đèn LED.",
                },
                {
                    "key": "d",
                    "html": "d) Nếu thay thanh Zn bằng thanh Ag thì thanh Cu vẫn đóng vai trò là cực dương của pin.",
                    "answer": False,
                    "explain": "<b>Sai.</b> Do E°(Cu<sup>2+</sup>/Cu) = +0,340 V &lt; E°(Ag<sup>+</sup>/Ag) = +0,799 V nên Cu hoạt động mạnh hơn Ag và trở thành cực âm (anode).",
                },
            ],
        },
        {
            "id": "p2_c2",
            "label": "Câu 2",
            "short": "II.2",
            "level": "Đúng / Sai",
            "prompt": "Xét pin Galvani Fe – Cu ở điều kiện chuẩn gồm điện cực Fe/FeSO<sub>4</sub> 1M và Cu/CuSO<sub>4</sub> 1M nối bằng cầu muối KCl bão hòa.",
            "items": [
                {
                    "key": "a",
                    "html": "a) Phản ứng hóa học xảy ra trong pin là: Fe(s) + Cu<sup>2+</sup>(aq) → Fe<sup>2+</sup>(aq) + Cu(s).",
                    "answer": True,
                    "explain": "<b>Đúng.</b> Fe (anode) bị oxi hóa: Fe → Fe<sup>2+</sup> + 2e; Cu<sup>2+</sup> (cathode) bị khử: Cu<sup>2+</sup> + 2e → Cu.",
                },
                {
                    "key": "b",
                    "html": "b) Sức điện động chuẩn của pin Fe – Cu bằng 0,780 V.",
                    "answer": True,
                    "explain": "<b>Đúng.</b> E°<sub>pin(Fe–Cu)</sub> = +0,340 − (−0,440) = <b>0,780 V</b>.",
                },
                {
                    "key": "c",
                    "html": "c) Trong quá trình pin hoạt động, nồng độ ion Fe<sup>2+</sup> giảm dần và màu xanh dung dịch CuSO<sub>4</sub> đậm dần.",
                    "answer": False,
                    "explain": "<b>Sai.</b> Ngược lại: [Fe<sup>2+</sup>] <b>tăng dần</b> do Fe tan ra, còn [Cu<sup>2+</sup>] <b>giảm dần</b> nên màu xanh lam của dd CuSO<sub>4</sub> nhạt dần.",
                },
                {
                    "key": "d",
                    "html": "d) Sau một thời gian hoạt động, khối lượng thanh Fe giảm xuống và khối lượng thanh Cu tăng lên.",
                    "answer": True,
                    "explain": "<b>Đúng.</b> Thanh Fe (anode) tan dần nên khối lượng giảm; Cu sinh ra bám lên thanh Cu (cathode) nên khối lượng tăng.",
                },
            ],
        },
    ],
    "part3": [
        {
            "id": "p3_c1",
            "label": "Câu 1",
            "short": "III.1",
            "level": "Trả lời ngắn",
            "prompt": "Pin điện hóa X – Cu ở điều kiện chuẩn có sức điện động chuẩn là 0,597 V. Biết kim loại X là cực âm (anode). Tính giá trị thế điện cực chuẩn E°<sub>X<sup>n+</sup>/X</sub> (đơn vị V, làm tròn đến hàng phần nghìn).",
            "unit": "V",
            "expected": -0.257,
            "tolerance": 0.0005,
            "displayAnswer": "−0,257 V",
            "explain": "Ta có E°<sub>pin(X–Cu)</sub> = E°(Cu<sup>2+</sup>/Cu) − E°(X<sup>n+</sup>/X) = 0,597 V.<br/>⇒ E°(X<sup>n+</sup>/X) = 0,340 − 0,597 = <b>−0,257 V</b>.",
        },
        {
            "id": "p3_c2",
            "label": "Câu 2",
            "short": "III.2",
            "level": "Trả lời ngắn",
            "prompt": "Xét pin Galvani Zn – Cu hoạt động theo phản ứng: Zn(s) + Cu<sup>2+</sup>(aq) → Zn<sup>2+</sup>(aq) + Cu(s). Khi khối lượng thanh Zn giảm 1,30 g (giả sử toàn bộ Cu sinh ra bám hết lên cathode), tính khối lượng thanh Cu tăng thêm (đơn vị gam, làm tròn đến hàng phần trăm).",
            "unit": "gam",
            "expected": 1.28,
            "tolerance": 0.005,
            "displayAnswer": "1,28 g",
            "explain": "n<sub>Zn tan</sub> = 1,30 / 65 = 0,02 mol.<br/>Theo PT: n<sub>Cu bám</sub> = n<sub>Zn</sub> = 0,02 mol ⇒ m<sub>Cu tăng</sub> = 0,02 × 64 = <b>1,28 g</b>.",
        },
    ],
    "part4": [
        {
            "id": "p4_c1",
            "label": "Câu 1★",
            "short": "IV.1★",
            "level": "Vận dụng cao ★",
            "prompt": "<b>(Thiết kế pin &amp; Biến đổi khối lượng điện cực):</b> Từ 4 cặp oxi hóa – khử: Al<sup>3+</sup>/Al, Fe<sup>2+</sup>/Fe, Cu<sup>2+</sup>/Cu và Ag<sup>+</sup>/Ag, hãy ghép thành pin Galvani có sức điện động chuẩn <b>lớn nhất</b>. Tính sức điện động chuẩn của pin đó (V) và xác định khối lượng thanh cathode tăng thêm (gam) khi khối lượng thanh anode giảm đi 0,54 gam (giả sử toàn bộ kim loại sinh ra bám hết lên cathode).",
            "pairOptions": [
                {"value": "", "text": "-- Chọn cặp điện cực (Anode – Cathode) --"},
                {"value": "Al-Ag", "text": "Pin Al – Ag (Anode: Al³⁺/Al ; Cathode: Ag⁺/Ag)"},
                {"value": "Al-Cu", "text": "Pin Al – Cu (Anode: Al³⁺/Al ; Cathode: Cu²⁺/Cu)"},
                {"value": "Fe-Ag", "text": "Pin Fe – Ag (Anode: Fe²⁺/Fe ; Cathode: Ag⁺/Ag)"},
                {"value": "Zn-Ag", "text": "Pin khác"},
            ],
            "expectedPair": "Al-Ag",
            "expectedE": 2.475,
            "expectedM": 6.48,
            "tolerance": 0.005,
            "hint": "Gợi ý: Để E°<sub>pin</sub> = E°<sub>cathode</sub> − E°<sub>anode</sub> lớn nhất, chọn cặp có E° nhỏ nhất làm anode và lớn nhất làm cathode; bảo toàn electron: 3·n<sub>Al</sub> = n<sub>Ag</sub>.",
            "explain": "Pin có E°<sub>pin</sub> lớn nhất ghép từ cặp có E° nhỏ nhất (Al<sup>3+</sup>/Al = −1,676 V) và lớn nhất (Ag<sup>+</sup>/Ag = +0,799 V) → <b>Pin Al – Ag</b>.<br/>• E°<sub>pin</sub> = +0,799 − (−1,676) = <b>2,475 V</b>.<br/>• Phản ứng: Al + 3Ag<sup>+</sup> → Al<sup>3+</sup> + 3Ag. Ta có n<sub>Al tan</sub> = 0,54 / 27 = 0,02 mol ⇒ n<sub>Ag bám</sub> = 3 × 0,02 = 0,06 mol ⇒ m<sub>Ag tăng</sub> = 0,06 × 108 = <b>6,48 g</b>.",
        },
        {
            "id": "p4_c2",
            "label": "Câu 2★",
            "short": "IV.2★",
            "level": "Vận dụng cao ★",
            "prompt": "<b>(Liên hệ điện lượng – Định luật Faraday):</b> Một pin Galvani Zn – Cu hoạt động ổn định, cung cấp dòng điện không đổi cường độ I = 0,5 A trong thời gian t = 965 giây. Tính khối lượng kim loại đồng (Cu) bám lên điện cực cathode trong khoảng thời gian trên (theo đơn vị gam, làm tròn đến hàng phần trăm).",
            "unit": "gam",
            "expected": 0.16,
            "tolerance": 0.005,
            "displayAnswer": "0,16 g",
            "hint": "Gợi ý: Số mol electron trao đổi n<sub>e</sub> = (I · t) / F, với F = 96 500 C/mol; tại cathode: Cu<sup>2+</sup> + 2e → Cu.",
            "explain": "Số mol electron trao đổi: n<sub>e</sub> = (I · t) / F = (0,5 × 965) / 96 500 = 0,005 mol.<br/>Tại cathode: Cu<sup>2+</sup> + 2e → Cu ⇒ n<sub>Cu</sub> = n<sub>e</sub> / 2 = 0,0025 mol ⇒ m<sub>Cu bám</sub> = 0,0025 × 64 = <b>0,16 g</b>.",
        },
    ],
}

NUM_RE = re.compile(r"^[-+]?\d*\.?\d+$")


def parse_chem_number(raw):
    """Chuẩn hóa số thập phân kiểu Việt Nam (dấu phẩy, dấu trừ Unicode, kèm đơn vị)."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    s = s.replace("−", "-").replace("–", "-").replace("—", "-").replace(",", ".")
    s = re.sub(r"\s*(gam|g|volt|v|mol)\s*$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", "", s)
    if not NUM_RE.match(s):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def tf_raw_score(correct_count):
    if correct_count == 4:
        return 1.0
    if correct_count == 3:
        return 0.5
    if correct_count == 2:
        return 0.25
    if correct_count == 1:
        return 0.1
    return 0.0


def get_public_quiz():
    """Trả về toàn bộ đề bài đã lược bỏ đáp án & lời giải để gửi về phía học sinh."""
    pub = copy.deepcopy(QUIZ_DATA)
    for q in pub["part1"]:
        q.pop("answer", None)
        q.pop("explain", None)
    for q in pub["part2"]:
        for it in q["items"]:
            it.pop("answer", None)
            it.pop("explain", None)
    for q in pub["part3"]:
        q.pop("expected", None)
        q.pop("tolerance", None)
        q.pop("displayAnswer", None)
        q.pop("explain", None)
    for q in pub["part4"]:
        for k in ("expectedPair", "expectedE", "expectedM", "expected", "tolerance", "displayAnswer", "explain"):
            q.pop(k, None)
    return pub


def grade_submission(answers, mode="advanced"):
    """Chấm điểm bài làm từ client và trả về cấu trúc chi tiết."""
    answers = answers if isinstance(answers, dict) else {}
    p1_ans = answers.get("p1") if isinstance(answers.get("p1"), dict) else {}
    p2_ans = answers.get("p2") if isinstance(answers.get("p2"), dict) else {}
    p3_ans = answers.get("p3") if isinstance(answers.get("p3"), dict) else {}
    p4_ans = answers.get("p4") if isinstance(answers.get("p4"), dict) else {}

    by_q = {}
    p1_correct = 0
    for q in QUIZ_DATA["part1"]:
        chosen = str(p1_ans.get(q["id"], "") or "").strip()
        ok = chosen == q["answer"]
        if ok:
            p1_correct += 1
        by_q[q["id"]] = {
            "status": "correct" if ok else "wrong",
            "chosen": chosen,
            "is_correct": ok,
        }
    p1_score = round(p1_correct * 1.0, 2)

    p2_raw = 0.0
    p2_score = 0.0
    for q in QUIZ_DATA["part2"]:
        q_ans = p2_ans.get(q["id"]) if isinstance(p2_ans.get(q["id"]), dict) else {}
        cnt = 0
        item_ok = {}
        for it in q["items"]:
            val = q_ans.get(it["key"])
            ok = (val is True or val is False) and (val == it["answer"])
            if ok:
                cnt += 1
            item_ok[it["key"]] = ok
        raw = tf_raw_score(cnt)
        p2_raw += raw
        p2_score += raw * 2.0
        st = "correct" if cnt == 4 else ("partial" if cnt > 0 else "wrong")
        by_q[q["id"]] = {
            "status": st,
            "correct_items": cnt,
            "raw_score": round(raw, 2),
            "scaled_score": round(raw * 2.0, 2),
            "item_ok": item_ok,
        }
    p2_raw = round(p2_raw, 2)
    p2_score = round(p2_score, 2)

    p3_correct = 0
    for q in QUIZ_DATA["part3"]:
        raw_val = str(p3_ans.get(q["id"], "") or "")
        num = parse_chem_number(raw_val)
        ok = (num is not None) and (abs(num - q["expected"]) <= q["tolerance"])
        if ok:
            p3_correct += 1
        by_q[q["id"]] = {
            "status": "correct" if ok else "wrong",
            "raw_input": raw_val,
            "is_correct": ok,
        }
    p3_score = round(p3_correct * 1.0, 2)

    total_10 = round(p1_score + p2_score + p3_score, 2)

    # Phần IV ★
    p4_count = 0
    q41 = QUIZ_DATA["part4"][0]
    pair_val = str(p4_ans.get("c1Pair", "") or "").strip()
    e_raw = str(p4_ans.get("c1E", "") or "")
    m_raw = str(p4_ans.get("c1M", "") or "")
    e_num = parse_chem_number(e_raw)
    m_num = parse_chem_number(m_raw)
    pair_ok = pair_val == q41["expectedPair"]
    e_ok = (e_num is not None) and (abs(e_num - q41["expectedE"]) <= q41["tolerance"])
    m_ok = (m_num is not None) and (abs(m_num - q41["expectedM"]) <= q41["tolerance"])
    c41_ok = pair_ok and e_ok and m_ok
    c41_part = (pair_ok or e_ok or m_ok) and not c41_ok
    if mode == "advanced" and c41_ok:
        p4_count += 1
    by_q[q41["id"]] = {
        "status": "correct" if c41_ok else ("partial" if c41_part else "wrong"),
        "pair_ok": pair_ok,
        "e_ok": e_ok,
        "m_ok": m_ok,
        "is_correct": c41_ok,
    }

    q42 = QUIZ_DATA["part4"][1]
    m42_raw = str(p4_ans.get("c2M", "") or "")
    m42_num = parse_chem_number(m42_raw)
    c42_ok = (m42_num is not None) and (abs(m42_num - q42["expected"]) <= q42["tolerance"])
    if mode == "advanced" and c42_ok:
        p4_count += 1
    by_q[q42["id"]] = {
        "status": "correct" if c42_ok else "wrong",
        "is_correct": c42_ok,
    }

    if total_10 >= 9.0 and (mode == "basic" or p4_count == 2):
        rank_label = "★ XUẤT SẮC"
    elif total_10 >= 8.0:
        rank_label = "GIỎI"
    elif total_10 >= 6.5:
        rank_label = "KHÁ"
    elif total_10 >= 5.0:
        rank_label = "ĐẠT CHUẨN"
    else:
        rank_label = "CẦN CỦNG CỐ"

    return {
        "p1_correct": p1_correct,
        "p1_score": p1_score,
        "p2_raw": p2_raw,
        "p2_score": p2_score,
        "p3_correct": p3_correct,
        "p3_score": p3_score,
        "total_10": total_10,
        "p4_count": p4_count,
        "rank_label": rank_label,
        "by_q": by_q,
    }


def get_review_payload(grading_result):
    """Tạo gói đáp án & lời giải từng câu (chỉ gửi khi allow_review=1 hoặc cho GV)."""
    by_q_res = grading_result.get("by_q", {})
    reviews = {}
    for q in QUIZ_DATA["part1"]:
        info = by_q_res.get(q["id"], {})
        reviews[q["id"]] = {
            "status": info.get("status", "wrong"),
            "answer": q["answer"],
            "explain": q["explain"],
        }
    for q in QUIZ_DATA["part2"]:
        info = by_q_res.get(q["id"], {})
        reviews[q["id"]] = {
            "status": info.get("status", "wrong"),
            "correct_items": info.get("correct_items", 0),
            "raw_score": info.get("raw_score", 0.0),
            "scaled_score": info.get("scaled_score", 0.0),
            "item_ok": info.get("item_ok", {}),
            "items": {it["key"]: {"answer": it["answer"], "explain": it["explain"]} for it in q["items"]},
        }
    for q in QUIZ_DATA["part3"]:
        info = by_q_res.get(q["id"], {})
        reviews[q["id"]] = {
            "status": info.get("status", "wrong"),
            "displayAnswer": q["displayAnswer"],
            "explain": q["explain"],
        }
    q41 = QUIZ_DATA["part4"][0]
    info41 = by_q_res.get(q41["id"], {})
    reviews[q41["id"]] = {
        "status": info41.get("status", "wrong"),
        "pair_ok": info41.get("pair_ok", False),
        "e_ok": info41.get("e_ok", False),
        "m_ok": info41.get("m_ok", False),
        "expectedPair": q41["expectedPair"],
        "displayAnswer": "Pin Al – Ag | E°pin = 2,475 V | m_Ag = 6,48 g",
        "explain": q41["explain"],
    }
    q42 = QUIZ_DATA["part4"][1]
    info42 = by_q_res.get(q42["id"], {})
    reviews[q42["id"]] = {
        "status": info42.get("status", "wrong"),
        "displayAnswer": q42["displayAnswer"],
        "explain": q42["explain"],
    }
    return reviews
