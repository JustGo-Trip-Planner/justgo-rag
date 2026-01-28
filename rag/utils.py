import unicodedata
import re

FALLBACK_PROVINCE_MAP = {
    "กรุงเทพมหานคร": "bangkok",
    "กระบี่": "krabi",
    "กาญจนบุรี": "kanchanaburi",
    "กาฬสินธุ์": "kalasin",
    "กำแพงเพชร": "kamphaeng_phet",
    "ขอนแก่น": "khon_kaen",
    "จันทบุรี": "chanthaburi",
    "ฉะเชิงเทรา": "chachoengsao",
    "ชลบุรี": "chonburi",
    "ชัยนาท": "chainat",
    "ชัยภูมิ": "chaiyaphum",
    "ชุมพร": "chumphon",
    "เชียงราย": "chiang_rai",
    "เชียงใหม่": "chiang_mai",
    "ตรัง": "trang",
    "ตราด": "trat",
    "ตาก": "tak",
    "นครนายก": "nakhon_nayok",
    "นครปฐม": "nakhon_pathom",
    "นครพนม": "nakhon_phanom",
    "นครราชสีมา": "nakhon_ratchasima",
    "นครศรีธรรมราช": "nakhon_si_thammarat",
    "นครสวรรค์": "nakhon_sawan",
    "นนทบุรี": "nonthaburi",
    "นราธิวาส": "narathiwat",
    "น่าน": "nan",
    "บึงกาฬ": "bueng_kan",
    "บุรีรัมย์": "buriram",
    "ปทุมธานี": "pathum_thani",
    "ประจวบคีรีขันธ์": "prachuap_khiri_khan",
    "ปราจีนบุรี": "prachin_buri",
    "ปัตตานี": "pattani",
    "พระนครศรีอยุธยา": "phra_nakhon_si_ayutthaya",
    "พะเยา": "phayao",
    "พังงา": "phang_nga",
    "พัทลุง": "phatthalung",
    "พิจิตร": "phichit",
    "พิษณุโลก": "phitsanulok",
    "เพชรบุรี": "phetchaburi",
    "เพชรบูรณ์": "phetchabun",
    "แพร่": "phrae",
    "ภูเก็ต": "phuket",
    "มหาสารคาม": "maha_sarakham",
    "มุกดาหาร": "mukdahan",
    "แม่ฮ่องสอน": "mae_hong_son",
    "ยโสธร": "yasothon",
    "ยะลา": "yala",
    "ร้อยเอ็ด": "roi_et",
    "ระนอง": "ranong",
    "ระยอง": "rayong",
    "ราชบุรี": "ratchaburi",
    "ลพบุรี": "lopburi",
    "ลำปาง": "lampang",
    "ลำพูน": "lamphun",
    "ศรีสะเกษ": "si_sa_ket",
    "สกลนคร": "sakon_nakhon",
    "สงขลา": "songkhla",
    "สตูล": "satun",
    "สมุทรปราการ": "samut_prakan",
    "สมุทรสงคราม": "samut_songkhram",
    "สมุทรสาคร": "samut_sakhon",
    "สระแก้ว": "sa_kaeo",
    "สระบุรี": "saraburi",
    "สิงห์บุรี": "sing_buri",
    "สุโขทัย": "sukhothai",
    "สุพรรณบุรี": "suphan_buri",
    "สุราษฎร์ธานี": "surat_thani",
    "สุรินทร์": "surin",
    "หนองคาย": "nong_khai",
    "หนองบัวลำภู": "nong_bua_lamphu",
    "อำนาจเจริญ": "amnat_charoen",
    "อุดรธานี": "udon_thani",
    "อุตรดิตถ์": "uttaradit",
    "อุทัยธานี": "uthai_thani",
    "อุบลราชธานี": "ubon_ratchathani",
    "อ่างทอง": "ang_thong"
}

def sanitize_folder_name(name: str) -> str:
    original = name.strip()

    if original in FALLBACK_PROVINCE_MAP:
        return FALLBACK_PROVINCE_MAP[original]

    name = unicodedata.normalize('NFKD', original).encode('ascii', 'ignore').decode('ascii')
    name = re.sub(r'[^a-zA-Z0-9_-]', '_', name)
    if not name.strip('_'):
        return "unknown_province"
    return name.lower()
