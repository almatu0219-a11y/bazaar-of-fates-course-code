"""紫微飛星（宮干飛化）：使用者的老師屬占驗派、兼用飛星（2026-12-10 使用者確認）。

- 宮干飛化：每一宮用自己的宮干（五虎遁）照四化表化出祿權科忌，化到哪顆星、那顆星在哪一宮，就是「飛入」哪一宮；
  飛忌入某宮，同時「沖」它的對宮（入＝執著、卡住的地方；沖＝實際被破壞、失去的東西）。
- 前因（飛入）：哪些宮的宮干把祿、忌飛進這一宮。
- 後果（忌轉忌）：忌落在某宮後，再看落點那一宮的宮干把忌飛到哪裡，一路追 3 站（使用者 2026-12-11 定；原本只追一站）；
  遇到自化忌、飛回走過的宮、或星不在盤上就提前停。第 1 站是直接後果，第 2、3 站是後續發展，越後面越弱。
- 祿隨忌走：同一宮飛出的祿與忌一起看，好處最後跟著忌走，落到忌的那一宮。
- 暗合宮（六合）：子丑、寅亥、卯戌、辰酉、巳申、午未，檯面下的牽動。
- 大限、流年的宮位沿用本命宮干（使用者確認）：流年某宮在哪個地支，就用那一宮原本的宮干飛。
- 只交給 AI 解釋前因後果，不計入吉平凶分數（使用者確認，日後依驗證日誌再議）。
"""
from __future__ import annotations

from fortune.ziwei import engine as Z

HOW = ("宮干飛化（飛星派）：每一宮用自己的宮干（五虎遁）照四化表化出祿權科忌，化到的星在哪一宮就是飛入哪一宮；"
       "飛忌入某宮也沖它的對宮（入＝執著卡住、沖＝實際受損）。忌轉忌：忌落點那一宮的宮干再飛忌，追 3 站（遇自化忌或飛回走過的宮就停）；第 1 站是直接後果，第 2、3 站是後續發展、越後面越弱。"
       "祿隨忌走：同一宮飛出的祿最後跟著忌走。大限、流年沿用本命宮干。飛化只說明前因後果，不計入吉凶分數。")
HOW_ANHE = "暗合宮（六合）：子丑、寅亥、卯戌、辰酉、巳申、午未兩兩相合，代表檯面下的牽動、私下的人事。"


# 《紫微攻略2》第三章（使用者 2026-12-14 讀書筆記整理，改寫）：各宮飛忌入夫妻宮，感情空缺從哪裡來。
JI_INTO_FUQI = {
    "命宮": "自己的個性與基本態度引發對感情的需求與空缺，要配合命宮主星一起看",
    "兄弟宮": "和母親的教養、原生家庭的感情觀或同性手足的互動有關，可能期待伴侶像母親般照顧自己，或受家人看法影響",
    "交友宮": "交友態度、朋友的評價或異性緣影響感情選擇，有時也和異性手足或姻親的互動有關",
    "田宅宮": "原生家庭背景、對家與安全感的期待影響感情，容易想透過婚姻或伴侶建立理想中的家",
    "子女宮": "和對親密關係的態度與需求、或對小孩與家庭的期待有關；逢桃花星與煞星時較容易受親密關係或教養歧見影響",
    "財帛宮": "用錢態度與物質價值觀影響感情選擇，可能因金錢觀差異或財務壓力起爭執",
    "疾厄宮": "本命多和自己對身體、外在形象的看法或體質有關；運限則反映當時身心狀態、情緒起伏對感情的影響",
    "官祿宮": "生活重心、工作或學業影響感情；工作忙碌忽略伴侶，或把工作情緒帶回感情，容易有空缺與波折",
    "遷移宮": "內心想法、在意他人眼光影響擇偶與感情決定，可能表裡不一、受外界意見左右，或因外出、遠距離而有空缺",
    "福德宮": "感情的空缺來自對心靈契合的渴求，重視精神層面、品味與內在默契勝過物質條件；本命標準堅持、不易退讓，品味或默契不合容易摩擦；運限較難遇到真正契合的人、感情容易不穩，也可能因用錢態度或焦慮多疑影響關係，遇到契合的人則投入很深",
    "父母宮": "受父親、家族背景或家教影響深，可能把對家庭、父母角色的期待帶進感情",
}


# 《紫微攻略2》夫妻宮化忌入十二宮（使用者 2026-12-14、12-16 摘要，改寫）：官祿、田宅、子女、福德、交友、遷移、命宮。
JI_FROM_FUQI = {
    "官祿宮": ("感情態度或感情上的空缺，造成工作態度、生活重心或人生追求上的空缺與要求，把感情的能量投注到工作、學業或照顧家人上"
              "（官祿是夫妻的對宮，兩者互為彼此的內心；和官祿飛忌入夫妻方向相反，那是工作追求影響感情）。本命：感情的空缺是工作努力的強烈動力；"
              "官祿與夫妻同時有煞星或多顆桃花星時，才提醒留意職場上的感情糾葛。運限：那段時間感情的波折或互動會影響工作狀態與心情，"
              "單身可以把這股能量用來衝刺事業、累積實力，有伴侶則避免讓感情情緒干擾工作"),
    "田宅宮": ("感情態度影響和家人的關係或家裡的財庫，田宅有煞星時更容易動亂、破財（為了愛情不顧金錢與原生家庭，和家人不合的跡象較明顯）；"
              "運限上常是想成家、結婚，對家有期待，也是最期待婚姻的時機，田宅再有化祿則想存錢買房、為感情更努力"),
    "子女宮": ("運限上可能是想結婚或生小孩，或為感情花錢不手軟，讓親密關係或家庭安全感得到滿足；"
              "感情不順時也會連帶影響親密關係，可能想用孩子留住對方、證明這段感情，已經有孩子時要留意感情狀態影響親子關係"),
    # 《紫微攻略2》第四章補充（使用者 2026-12-16 讀書筆記整理，改寫）
    "福德宮": ("愛情是內心的靈魂，好的感情會讓人生整個改變，所以更要挑選真正心靈契合的伴侶；福德狀態不好時，感情容易帶來精神上的困擾，"
              "多半把注意力轉到學習新事物、提升心靈的事上就能化解，還能累積成人生的資源；"
              "和福德化忌入夫妻（用感情彌補心靈）方向相反，這是把心靈的追求放在感情上，身邊有人沒人都容易覺得寂寞、再好的戀情也難完全滿足；"
              "愛情也能成為很大的動力，宜挑能持續給自己溫暖與熱情的伴侶；運限出現時，是潛意識對這段感情有不安，夫妻宮再有煞星時更明顯"),
    "交友宮": ("本命：夫妻宮桃花星多時，容易把感情投射到朋友身上、和朋友搞曖昧，要拿捏好感情與友情的分寸；"
              "運限：有伴侶時，另一半會影響自己的交友，也可能牽動和對方姊妹、母親的關係，保持一點距離可以減少摩擦"),
    "遷移宮": ("感情帶來內心的空缺，在外表現容易用力過頭、人緣反而受影響（依化忌的星看：例如貪狼是太想要好人緣、武曲是讓人覺得斤斤計較）；"
              "空缺也會推動自己更努力變好，是為了愛人的期待願意全力以赴的人"),
    "命宮": "有了愛情就會努力讓人生更圓滿，感情是讓自己變得更好的動力",
}

# 《紫微攻略2》十二宮化忌入官祿宮（使用者 2026-12-14 摘要，改寫）：工作的動力從哪裡來。
# 「細節」與命宮一條取自使用者 2026-12-14 另貼的整理文（改寫；去掉宿命標籤與斷言，「代價」改寫成沖夫妻宮的平衡提醒）。
JI_INTO_GUANLU = {
    "命宮": ("自我要求高、追求完美，沒人逼也放不過自己，把工作當成證明自我價值的方式，閒下來容易焦慮；責任心重、凡事親力親為；"
             "這是個性決定事業，可以自己調整：適度要求自己也適度放鬆，例如官祿宮巨門常見的口舌紛爭，調整說話方式就能避開"),
    "財帛宮": "對金錢與財務的需求轉成努力工作的動力；細節：相信一分耕耘一分收穫，靠提升專業、多做事把錢穩穩賺進來，工作一停就擔心斷了財路",
    "福德宮": "內心精神層面的追求（想要精神上的成就感）推動工作表現；細節：不太懂得真正放鬆，休假時腦袋還在想工作，工作也是讓心安定下來的方式；選工作重視能不能滿足心靈，福德宮有文昌、文曲、化祿、化科或桃花星時，"
              "容易被藝術、創意、文化類的工作吸引，也可能為了理想放棄高位",
    "交友宮": "人際關係與同儕義氣，是在職場付出的原因；細節：動力常來自別人——客戶的需求、同儕的比較，或為了挺朋友、還人情而扛下責任",
    "兄弟宮": "受手足、母親或現金流的需求影響而投入工作；細節：兄弟宮也是現金位，可能為了照顧母親或手足，或對手頭現金不夠有不安，靠工作累積存款",
    "父母宮": ("因父母的期望、或想向長輩證明自己而拚事業；細節：習慣「表現好才被認可」，出社會後轉成對上司要求、頭銜、證照或績效的重視；"
              "本命：父親的期待帶來壓力，可能影響父子感情，父母宮有化祿時父親比較照顧、壓力較小；"
              "運限：可能是家族或父親不支持這份工作，父母宮有巨門、破軍、太陽、天相、天府、廉貞、文昌又有煞忌時，留意工作上的合約問題"),
    "疾厄宮": "自己的情緒與身體狀態直接牽動工作態度，心情好工作就順；細節：停下來反而覺得不對勁或焦躁，容易用高強度工作釋放能量，要留意過勞",
    "子女宮": "對子女、合夥或創作的責任感促使自己努力工作；細節：為了孩子的養育與未來再累也撐得住，沒有孩子時也可能是對團隊、學生或寵物的責任感",
    "田宅宮": "為了成家、買房或實現家庭目標而全力衝刺事業；細節：常是家裡的支柱，為了房子、養家或讓家人安穩而扛起經濟重擔",
    "遷移宮": "對外在世界與人生遠景的追求推動工作進展；細節：對外在環境有危機感、想在外面贏得尊重與肯定，不想輸的心推著自己衝刺；官祿有煞星時容易因為不滿意而想換工作；"
              "身宮和遷移宮同宮的人比較愛面子，在工作上特別努力；流年以下的短期運限偏向外出或別人態度這類實際事件",
}
JI_INTO_GUANLU["夫妻宮"] = (JI_FROM_FUQI["官祿宮"]   # 前一章「夫妻宮化忌入官祿」同一句，兩邊一致
                            + "；細節：可能是為了給伴侶更好的生活、扛起感情責任而打拼，也可能是相處不順時把工作當成避風港")
# 《紫微攻略2》第七章 十二宮化忌入財帛宮（使用者 2026-12-16 讀書筆記整理，改寫）：賺錢的動力從哪裡來。
# 目前內文只有命宮、子女宮、田宅宮（7-2、7-8、7-9）；遷移、交友、兄弟、父母、疾厄（7-3～7-7）只有標題，等使用者補內文。
JI_INTO_CAIBO = {
    "命宮": ("個性與人生態度造成理財上的空缺與不安全感，因而追求金錢；和生年化忌在財帛（天生的理財認知）相似，"
             "但這是個性造成的，調整個性就能改變；可以替自己設定喜歡的目標，把對錢的焦慮變成賺錢、存錢的動力。"
             "運限出現時是真的有財務缺口要填補，也可能因此累積不錯的財富；留意是不是個性造成的，例如命宮有煞星時理財太衝動，"
             "或命宮同時化權入交友宮，太愛幫朋友而影響財務"),
    "子女宮": ("對家與孩子的期待造成財務空缺：本命是願意為家人、為孩子的教育付出很多金錢，給了還覺得不夠，所以覺得要努力賺錢；"
              "子女宮是田宅的對宮，是對家的內心期待，常把對家的想望投射在孩子身上；也可能為親密關係花錢。"
              "運限出現時，有孩子多半是在孩子身上花錢；沒有孩子時看子女宮「財庫、家外面」的意思，是存錢或在外花費造成的缺口；"
              "流月、流日這種短時間更接近事件，多半是外出破財，子女宮有煞星時可能是無故破財，做生意的人要特別留意"),
    "田宅宮": ("家人、對家的情感造成財務空缺，會為了家和家人努力賺錢，希望讓家人過得更好；田宅有煞星時也容易破財。"
              "運限出現時，田宅有煞星可能是破財讓資金調度出問題，田宅化忌入財帛則可能是家人有金錢需求，讓自己覺得要更認真賺錢"),
    # 《紫微攻略4》第四章（使用者 2026-12-16）
    "交友宮": ("朋友、人際關係造成財務空缺：本命是重義氣、願意和朋友通財，要留意為朋友花太多錢；"
              "運限出現時要留意因為交友或人際問題而破財，資源不足時別為朋友過度付出"),
}
# 《紫微攻略4》第四章（使用者 2026-12-16）：交友宮化忌入財庫或官祿＝因人際破財或工作受阻
JI_FROM_JIAOYOU = {
    "子女宮": "因為交友、人際問題動到財庫，要留意因朋友破財（借貸、合夥、作保都要多想）",
    "田宅宮": "因為交友、人際問題動到財庫，要留意因朋友破財（借貸、合夥、作保都要多想）",
    "官祿宮": "因為人際關係或同事、合作對象的問題讓工作受阻",
}
# 六親宮宮干化祿入財帛、子女、田宅（財庫）：本命是能靠人際或家庭關係得到財富，運限是那段時間有機會因為別人進財
LIUQIN = ("父母宮", "兄弟宮", "夫妻宮", "子女宮", "交友宮", "田宅宮")
LU_INTO_KU = ("財帛宮", "子女宮", "田宅宮")

# 《紫微攻略2》第六章 官祿宮化忌入十二宮（使用者 2026-12-16 讀書筆記整理，改寫）：
# 和「各宮化忌入官祿」方向相反——是工作與人生追求，造成那一宮的空缺。
JI_FROM_GUANLU = {
    "父母宮": "工作與人生追求容易和父親、家族的期待起衝突；父母宮又有化權時父親較強勢、希望自己聽話，衝突更明顯",
    "疾厄宮": "工作讓自己心情不好、情緒受影響；疾厄宮又飛忌到其他宮時，工作的情緒可能再帶到那一宮（例如到夫妻宮就影響感情）",
    "財帛宮": "為了夢想覺得需要錢：賺錢是為了讓夢想更容易完成，在追夢的過程裡其實不太在乎錢",
    "田宅宮": ("因為工作和家人疏離、不常回家，甚至起紛爭；田宅宮又有化權時，可能有兩個住處，"
              "或人不常在家卻想主導家裡的事、希望被家人尊重，溝通不良時更容易起紛爭；本命是個性上願意為事業夢想犧牲家庭；"
              "運限是那段時間因工作和家人疏離、也更想要有個家；田宅也是財庫與合夥，再有煞星要留意破財或合夥、合作出問題（沒有合夥就不必擔心）"),
    "兄弟宮": ("因為工作和家人疏離，又想得到母親或同性手足的支持；本命：母親可能不滿意自己選的工作或工作類型；"
              "運限：年紀小時是學業、年紀大時是工作讓母子或手足關係緊張，會轉向朋友尋求支持，交友宮煞星多時要留意"),
    "命宮": "因為工作而對自己要求很高、很努力",
}
GUANLU_SELF_JI = ("官祿宮自化忌：覺得自己在工作上還不夠，因不足而產生追求與動力（壓力是成長的動力）；"
                  "細節：標準高也容易自我懷疑、反覆調整，提醒留意內耗、適時肯定自己")
GUANLU_CHONG = ("化忌入官祿同時沖夫妻宮：工作投入越多，越要留意留時間給伴侶與生活，"
                "這是平衡的提醒，不是說感情一定會出問題；覺察逼自己停不下來的是哪一宮的空缺，分清責任與焦慮")

def anhe(b: int) -> int:
    """地支 index 的六合（暗合）宮：子丑、寅亥、卯戌、辰酉、巳申、午未。"""
    return (1 - b) % 12


def _stars(p) -> set[str]:
    if isinstance(p, dict):
        return set(p["major"] + p["lucky"] + p["unlucky"] + p["other"])
    return set(p.major + p.lucky + p.unlucky + p.other)


def _stem(p) -> str:
    return p["stem"] if isinstance(p, dict) else p.stem


def flies(palaces, b: int, variant: str = "standard") -> list[tuple[str, str, int | None]]:
    """地支 b 那一宮的宮干飛出的四化：[(化X, 星, 落點地支 or None)]。palaces 依地支 index 排（engine 或 payload 皆可）。"""
    where = {s: i for i, p in enumerate(palaces) for s in _stars(p)}
    return [(h, s, where.get(s)) for s, h in zip(Z.sihua_for(_stem(palaces[b]), variant), Z.HUA_NAMES)]


def target(palaces, b: int, hua: str, variant: str = "standard") -> int | None:
    return next((t for h, _, t in flies(palaces, b, variant) if h == hua), None)


def fly_map(palaces, variant: str = "standard") -> dict[int, dict[str, int | None]]:
    """每一宮（地支）→ {化祿: 落點地支, …}。"""
    return {b: {h: t for h, _, t in flies(palaces, b, variant)} for b in range(12)}


JI_STEPS = 3      # 忌轉忌追幾站（使用者 2026-12-11）


def ji_chain(palaces, b: int, variant: str = "standard", steps: int = JI_STEPS) -> tuple[int | None, list[tuple[int, str, int | None]], str]:
    """地支 b 的宮干飛忌落點，以及從落點起的忌轉忌：(落點, [(從哪宮, 忌星, 到哪宮)], 停止原因)。
    遇到自化忌（落回自己）、飛回走過的宮、或忌星不在盤上就停；走滿 steps 站也停。"""
    first = target(palaces, b, "化忌", variant)
    if first is None or first == b:
        return first, [], ""
    seen, cur, hops = {b, first}, first, []
    for _ in range(steps):
        s = next(s for h, s, _ in flies(palaces, cur, variant) if h == "化忌")
        nxt = target(palaces, cur, "化忌", variant)
        hops.append((cur, s, nxt))
        if nxt is None:
            return first, hops, "忌星不在盤上，停止"
        if nxt == cur:
            return first, hops, "自化忌，停在此宮"
        if nxt in seen:
            return first, hops, "飛回走過的宮，停止"
        seen.add(nxt)
        cur = nxt
    return first, hops, f"已追 {steps} 站"


def palace_facts(c, variant: str, Fact) -> list:
    """本命十二宮的飛化事實：ziwei.feihua.{宮}（飛出、忌轉忌、祿隨忌走）與 ziwei.feiru.{宮}（被哪些宮飛祿、飛忌進來）。"""
    pal = c.palaces
    name = lambda b: pal[b].name   # noqa: E731
    fm = fly_map(pal, variant)
    out = []
    for pname in Z.PALACE_NAMES:
        b = next(i for i, p in enumerate(pal) if p.name == pname)
        parts, notes = [], []
        for h, s, t in flies(pal, b, variant):
            if t is None:
                parts.append(f"{h[-1]}→（{s}不在盤上）")
                continue
            dest = "本宮（自化）" if t == b else name(t)
            parts.append(f"{h[-1]}→{dest}" + (f"（沖{name((t + 6) % 12)}）" if h == "化忌" else ""))
            notes.append(f"{s}{h}在{name(t)}")
        tj = fm[b]["化忌"]
        first, hops, why = ji_chain(pal, b, variant)
        if hops:
            steps = [f"第{i}站：{name(fr)}宮干{pal[fr].stem}飛{st}化忌入"
                     + ("（星不在盤上）" if to is None else ("本宮（自化）" if to == fr else f"{name(to)}（沖{name((to + 6) % 12)}）"))
                     for i, (fr, st, to) in enumerate(hops, 1)]
            notes.append(f"忌轉忌：忌落{name(first)}後，" + "→".join(steps) + f"（{why}；第1站是直接後果，第2、3站是後續發展、越後面越弱）")
        if pname == "夫妻宮" and tj is not None and tj != b and name(tj) in JI_FROM_FUQI:
            notes.append(f"夫妻宮化忌入{name(tj)}＝因為感情態度或感情上的空缺，造成{name(tj)}的空缺與需求；"
                         f"空缺帶來不甘願與壓力，也是拚搏的動力：{JI_FROM_FUQI[name(tj)]}")
        if pname == "交友宮" and tj is not None and tj != b and name(tj) in JI_FROM_JIAOYOU:
            notes.append(f"交友宮化忌入{name(tj)}＝{JI_FROM_JIAOYOU[name(tj)]}；運限出現時更要留意，本命是交友態度上的提醒")
        if pname == "官祿宮" and tj is not None and tj != b and name(tj) in JI_FROM_GUANLU:
            notes.append(f"官祿宮化忌入{name(tj)}＝因為工作與人生追求，造成{name(tj)}的空缺與需求（和{name(tj)}化忌入官祿方向相反）："
                         f"{JI_FROM_GUANLU[name(tj)]}")
        if pname == "官祿宮" and tj == b:
            notes.append(GUANLU_SELF_JI + "；" + GUANLU_CHONG)
        tl = fm[b]["化祿"]
        if tl is not None and tj is not None and tl != tj:
            notes.append(f"祿隨忌走：祿入{name(tl)}，最後跟著忌落到{name(tj)}")
        out.append(Fact(id=f"ziwei.feihua.{pname}", group="飛化", label=f"{pname}（{pal[b].stem}干）飛化",
                        value="、".join(parts), note="；".join(notes), how=HOW))
    for pname in Z.PALACE_NAMES:
        b = next(i for i, p in enumerate(pal) if p.name == pname)
        got = [f"{name(src)}飛{h[-1]}入" for src in range(12) for h in ("化祿", "化忌") if src != b and fm[src][h] == b]
        if got:
            note = "誰把祿、忌飛進這一宮＝這一宮的事由哪裡引起"
            if pname == "夫妻宮":
                why = [f"{name(src)}：{JI_INTO_FUQI[name(src)]}" for src in range(12)
                       if src != b and fm[src]["化忌"] == b and name(src) in JI_INTO_FUQI]
                if why:
                    note += ("；化忌入夫妻宮＝感情空缺的來源（本命是天生的感情態度，運限才是那段時間的事件；"
                             "要配合化忌的星、煞星與桃花星一起看，不代表注定沒有好姻緣）：" + "；".join(why))
            if pname in LU_INTO_KU:
                lu = [name(src) for src in range(12) if src != b and fm[src]["化祿"] == b and name(src) in LIUQIN and name(src) != pname]
                if lu:
                    note += (f"；{'、'.join(lu)}化祿入{pname}（財帛或財庫）＝本命是能靠人際或家庭關係得到財富，"
                             "運限是那段時間有機會因為別人進財（六親宮宮干化祿入財，使用者流派）")
            if pname == "財帛宮":
                why = [f"{name(src)}：{JI_INTO_CAIBO[name(src)]}" for src in range(12)
                       if src != b and fm[src]["化忌"] == b and name(src) in JI_INTO_CAIBO]
                if why:
                    note += ("；化忌入財帛宮＝賺錢動力的來源（化祿在財帛賺錢開心但容易放鬆，化忌的不安全感會一直鞭策自己；"
                             "本命是天生對錢的態度，運限才是那段時間真的出現的財務狀況）：" + "；".join(why))
            if pname == "官祿宮":
                why = [f"{name(src)}：{JI_INTO_GUANLU[name(src)]}" for src in range(12)
                       if src != b and fm[src]["化忌"] == b and name(src) in JI_INTO_GUANLU]
                if why:
                    note += ("；化忌入官祿宮＝工作動力的來源（空缺是動力，不是壞事；本命是天生的工作動機，運限才是那段時間的事件）："
                             + "；".join(why) + "；" + GUANLU_CHONG)
            out.append(Fact(id=f"ziwei.feiru.{pname}", group="飛化", label=f"{pname}的來因（飛入）",
                            value="、".join(got), note=note, how=HOW))
    return out


def overlay_feiji(c, cur, year: int, variant: str) -> tuple[str, str]:
    """流年十二宮各自的宮干飛忌（沿用本命宮干），寫成流年＝大限＝本命；以及流年化忌疊、沖生年忌與大限忌。"""
    pal = c.palaces
    yb = (year - 4) % 12
    dl = Z.BRANCHES.index(cur.branch) if cur else None
    nm = lambda life, b: Z.PALACE_NAMES[(life - b) % 12]   # noqa: E731

    def where(b: int) -> str:
        return f"流年{nm(yb, b)}" + (f"＝大限{nm(dl, b)}" if dl is not None else "") + f"＝本命{pal[b].name}"

    fm = fly_map(pal, variant)
    lines = []
    for k, pname in enumerate(Z.PALACE_NAMES):
        b = (yb - k) % 12
        t = fm[b]["化忌"]
        if t is not None:
            lines.append(f"流年{pname}（{pal[b].stem}干）飛忌入{'本宮（自化）' if t == b else where(t)}")
    star_b = {s: i for i, p in enumerate(pal) for s in _stars(p)}
    ji = {"流年": star_b.get(Z.sihua_for(Z.STEMS[(year - 4) % 10], variant)[3])}
    ji["生年"] = star_b.get(Z.sihua_for(Z.STEMS[(c.lunar["year"] - 4) % 10], variant)[3])
    if cur:
        ji["大限"] = star_b.get(Z.sihua_for(cur.stem, variant)[3])
    hit = []
    if ji["流年"] is not None:
        for other in ("大限", "生年"):
            if ji.get(other) is None:
                continue
            if ji[other] == ji["流年"]:
                hit.append(f"流年忌疊{other}忌（同在{where(ji['流年'])}）")
            elif (ji[other] + 6) % 12 == ji["流年"]:
                hit.append(f"流年忌沖{other}忌（流年忌在{where(ji['流年'])}，{other}忌在對宮）")
    return "；".join(lines), "；".join(hit) or "流年忌沒有疊或沖大限忌、生年忌"
