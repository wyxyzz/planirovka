import json
from math import ceil, hypot
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


ROOT = Path(__file__).resolve().parent
MODEL = ROOT.parent / "01-plan" / "plan-76-3d-revised.oas.json"
RESULT = ROOT / "Квартира 76 - план отделки и материалы.pdf"
model = json.loads(MODEL.read_text(encoding="utf-8-sig"))
width, height = landscape(A3)
font_dir = Path(r"C:\Windows\Fonts")
pdfmetrics.registerFont(TTFont("Plan", str(font_dir / "arial.ttf")))
pdfmetrics.registerFont(TTFont("PlanBold", str(font_dir / "arialbd.ttf")))
c = Canvas(str(RESULT), pagesize=(width, height), pageCompression=1)
c.setTitle("Квартира 76 - план отделки и материалы")
c.setSubject("Полы, обои и ведомость закупки Лемана ПРО")

INK, MUTED, RULE, ACCENT = "#263633", "#54605a", "#d9dfd8", "#27746a"
TILE, OAK, WALL = "#e0cdb1", "#cba77f", "#f1ede1"
WET, JOIN, OTHER = "#a36b46", "#546c94", "#d8ded8"
TILE_LINK = "https://barnaul.lemanapro.ru/promo/"
LAM_LINK = "https://lemanapro.ru/product/laminat-quick-step-bubble-dub-katun-33-klass-tolshchina-8-mm-s-faskoy-1596-m-vodostoykost-24-chasa-84868455/"
WALL_LINK = "https://samara.lemanapro.ru/rooms/otdelochnye-materialy-dlya-prihozhey/"
SCALE = 72 / 25.4 / 30
X0, Y0 = 160, 622
SIDE = 810
TILE_AREA, LAM_AREA = 3.75 + 3.02, 11.44 + 5.11
TILE_BOX, LAM_BOX = 1.587, 1.596
TILE_N, LAM_N = ceil(TILE_AREA * 1.10 / TILE_BOX), ceil(LAM_AREA * 1.10 / LAM_BOX)
TILE_TOTAL, LAM_TOTAL = TILE_N * TILE_BOX, LAM_N * LAM_BOX
WALL_LENGTHS = (4385, 3775, 6275, 2175, 1890, 600)
ROUGH_HEIGHT, TRIM, ROLL_LENGTH, ROLL_WIDTH = 2650, 100, 10000, 1060
STRIPS = sum(ceil(length / ROLL_WIDTH) for length in WALL_LENGTHS)
STRIPS_PER_ROLL = ROLL_LENGTH // (ROUGH_HEIGHT + TRIM)
ROLLS = ceil(STRIPS / STRIPS_PER_ROLL)


def num(n, digits=2):
    return f"{n:.{digits}f}".replace(".", ",")


def at(x, z):
    return X0 + x * SCALE, Y0 - z * SCALE


def t(x, y, value, size=10, color=INK, bold=False, align="left"):
    c.setFont("PlanBold" if bold else "Plan", size)
    c.setFillColor(HexColor(color))
    {"left": c.drawString, "center": c.drawCentredString, "right": c.drawRightString}[align](x, y, value)


def wrap(x, y, value, space, size=10, leading=15):
    row = ""
    for word in value.split():
        line = (row + " " + word).strip()
        if row and pdfmetrics.stringWidth(line, "Plan", size) > space:
            t(x, y, row, size, MUTED)
            row, y = word, y-leading
        else:
            row = line
    if row:
        t(x, y, row, size, MUTED)
    return y-leading


def line(a, b, color=INK, weight=1, dash=None):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(weight)
    c.setDash(dash or [])
    c.line(*a, *b)
    c.setDash([])


def segment(a, b, color=INK, weight=1, dash=None):
    line(at(*a), at(*b), color, weight, dash)


def rect(x, y, w, h, fill, stroke=None):
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(HexColor(stroke or fill))
    c.setLineWidth(.5)
    c.rect(x, y, w, h, fill=1, stroke=bool(stroke))


def panel(bounds, fill):
    x1, z1, x2, z2 = bounds
    x, y = at(x1, z2)
    rect(x, y, (x2-x1)*SCALE, (z2-z1)*SCALE, fill)


def hatch(bounds, material):
    x1, z1, x2, z2 = bounds
    x, y = at(x1, z2)
    c.saveState()
    clip = c.beginPath()
    clip.rect(x, y, (x2-x1)*SCALE, (z2-z1)*SCALE)
    c.clipPath(clip, stroke=0)
    if material == "tile":
        for px in range(4325, 6500, 420):
            segment((px, 0), (px, 3800), "#a78b70", .55)
        for pz in range(202, 3950, 420):
            segment((4300, pz), (6300, pz), "#a78b70", .55)
    else:
        for r, pz in enumerate(range(0, 3950, 190)):
            segment((0, pz), (4390, pz), "#9c7958", .42)
            for px in range(-1000 + (r % 3)*400, 4450, 1200):
                segment((px, pz), (px, pz+190), "#9c7958", .42)
    c.restoreState()


def walls():
    for wall in model["walls"]:
        a = (wall["from"]["x"], -wall["from"]["y"])
        b = (wall["to"]["x"], -wall["to"]["y"])
        length = hypot(b[0]-a[0], b[1]-a[1])

        def along(p):
            return (a[0]+(b[0]-a[0])*p/length, a[1]+(b[1]-a[1])*p/length)

        start = 0
        pieces = sorted((o for o in model["openings"] if o["in_wall"] == wall["id"]),
                        key=lambda o: o["position_along_wall_mm"])
        for o in pieces:
            lo = o["position_along_wall_mm"]
            hi = lo + o["width_mm"]
            segment(along(start), along(lo), INK, 2.4)
            if o["opening_type"] == "window":
                segment(along(lo), along(hi), "#628c91", 2)
            start = hi
        segment(along(start), b, INK, 2.4)
    for a,b in model["metadata"]["door_leaves"]:
        segment(a,b,"#778a84",.8,[3,2])


def dimensions():
    for x1, x2 in [(0,3035),(3035,4385),(4385,6275)]:
        p, q = at(x1,-430), at(x2,-430)
        line(p,q,MUTED,.7)
        for x,y in [p,q]:
            line((x-3,y-4),(x+3,y+4),MUTED,.65)
        t((p[0]+q[0])/2,p[1]+7,str(x2-x1),9,MUTED,True,"center")
    p,q = at(-1260,0),at(-1260,3775)
    line(p,q,MUTED,.7)
    for x,y in [p,q]:
        line((x-4,y-2),(x+4,y+2),MUTED,.65)
    c.saveState()
    c.translate(p[0]-6,(p[1]+q[1])/2)
    c.rotate(90)
    t(0,0,"3775",9,MUTED,True,"center")
    c.restoreState()
    p,q = at(0,4060),at(1000,4060)
    line(p,q,MUTED,.7)
    for x,y in [p,q]:
        line((x,y-3),(x,y+3),MUTED,.65)
    t((p[0]+q[0])/2,p[1]-13,"1 м",8,MUTED,True,"center")


def label(x,z,title,sub=None):
    x,y=at(x,z)
    span=max(pdfmetrics.stringWidth(title,"PlanBold",10),pdfmetrics.stringWidth(sub or "","Plan",8))+16
    rect(x-span/2,y-16 if sub else y-7,span,32 if sub else 23,"#fbfaf6")
    t(x,y+3,title,10,INK,True,"center")
    if sub:
        t(x,y-9,sub,8,MUTED,False,"center")


def shell(title,subtitle,number):
    rect(0,0,width,height,"#ffffff")
    rect(0,height-13,width,13,ACCENT)
    t(42,height-42,"ЖК «ДРУЖБА»   /   КВАРТИРА 76   /   ОТДЕЛКА",11,ACCENT,True)
    t(40,height-92,title,31,INK,True)
    t(42,height-116,subtitle,11,MUTED)
    line((42,height-137),(width-42,height-137),RULE)
    line((792,133),(792,height-156),RULE)
    line((42,72),(width-42,72),RULE)
    t(42,49,"Все размеры на чертеже в мм. Масштаб 1:30 при печати A3 без подгонки. Чистовые привязки сверить по обмеру.",8.6,MUTED)
    t(42,34,"Геометрия: план застройщика и модель plan-76-3d-revised. Площади для закупки взяты из экспликации застройщика.",8.6,MUTED)
    t(width-42,44,number,10,ACCENT,True,"right")


def link(x,y,title,url):
    t(x,y,title,9,ACCENT,True)
    c.linkURL(url,(x,y-3,x+pdfmetrics.stringWidth(title,"PlanBold",9),y+9),relative=0)


def card(x,y,fill,code,name,info,link_label,url):
    rect(x,y-17,31,31,fill,"#b5b6a7")
    t(x+15.5,y-6,code,9,INK,True,"center")
    t(x+45,y+2,name,13,INK,True)
    yy=y-22
    for paragraph in info:
        yy=wrap(x+45,yy,paragraph,285,10,14)-5
    link(x+45,yy,link_label,url)


shell("План напольных покрытий",
      "Один керамогранит в ванной и прихожей. Ламинат непрерывно в комнате и кухне-нише.","ОТД-01 / 02")
tile_bath=(4475,0,6275,2085)
tile_hall=(4385,2175,6275,3775)
tile_threshold=(4475,2085,5275,2175)
lam=(0,0,4385,3775)
for bounds,material,color in [(lam,"wood",OAK),(tile_bath,"tile",TILE),
                              (tile_hall,"tile",TILE),(tile_threshold,"tile",TILE)]:
    panel(bounds,color)
    hatch(bounds,material)
panel((-1070,0,0,2980),"#edf0eb")
walls()
dimensions()
segment((4385,2175),(4385,3775),JOIN,2.8,[7,3])
label(1870,1300,"П-02 · ЛАМИНАТ","Комната 11,44 м² + кухня-ниша 5,11 м²")
label(5360,1010,"П-01 · КЕРАМОГРАНИТ","Ванная 3,75 м²")
label(5370,3040,"П-01 · КЕРАМОГРАНИТ","Прихожая 3,02 м²")
label(-535,1300,"ЛОДЖИЯ","Вне расчёта")
segment((880,2470),(3150,2470),"#60503f",1.55)
segment((3020,2390),(3150,2470),"#60503f",1.55)
segment((3020,2550),(3150,2470),"#60503f",1.55)
t(*at(2015,2390),"Вдоль от лоджии в сторону кухни",9,"#60503f",True,"center")
line((43,188),(73,188),JOIN,2.5,[7,3])
t(83,185,"Стык ламината и плитки. По линии торца стены санузла, в плоскости прохода.",10,INK,True)
wrap(43,158,"Укладка плитки прямая. Швы в ванной и прихожей совмещены через дверной проём. Сетка предварительная: подрезку и положение шва уточнить по фактическому калибру плитки, ширине шва и размерам чистовых стен.",703,10,15)
wrap(43,119,"Для ламината сохранить компенсационный зазор по инструкции производителя. Тип переходного профиля выбрать по фактической разнице уровней покрытий.",703,10,15)
card(SIDE,654,TILE,"П-01","Cersanit Glamstone, бежевый",
     ["Арт. 89452775 · матовый глазурованный керамогранит, 420 × 420 мм.",
      f"Ванная и прихожая: {num(TILE_AREA)} м². С запасом 10%: {num(TILE_AREA*1.10)} м².",
      f"Закупка: {TILE_N} коробок × {num(TILE_BOX,3)} м² = {num(TILE_TOTAL,3)} м²."],
     "Каталог «Лемана ПРО» Барнаул, арт. 89452775",TILE_LINK)
card(SIDE,475,OAK,"П-02","Quick-Step Bubble «Дуб Катунь»",
     ["Арт. 84868455 · 33 класс, 1200 × 190 × 8 мм, фаска. Заявленная водостойкость 24 ч.",
      f"Комната и кухня-ниша: {num(LAM_AREA)} м². С запасом 10%: {num(LAM_AREA*1.10)} м².",
      f"Закупка: {LAM_N} коробок × {num(LAM_BOX,3)} м² = {num(LAM_TOTAL,3)} м²."],
     "Карточка «Дуб Катунь» в «Лемана ПРО»",LAM_LINK)
t(SIDE,288,"Что уточнить в магазине",11,INK,True)
wrap(SIDE,268,"Остатки в выбранном магазине Барнаула не подтверждены. Для ванной попросить техническую карточку с характеристикой сцепления на мокром полу. Матовая фактура сама по себе класс сцепления не подтверждает.",330,10,15)
wrap(SIDE,186,"Плитку брать одного тона и калибра. Ламинат проверить по фактическому образцу рядом с плиткой при дневном и тёплом искусственном свете.",330,10,15)
c.showPage()

shell("План отделки стен и обои",
      "Тёплый молочный фон в сухой зоне. Кухонный фартук и стены ванной выделены отдельно.","ОТД-02 / 02")
panel(lam,"#faf8f0")
panel(tile_bath,"#f0e8df")
panel(tile_hall,"#faf8f0")
panel((-1070,0,0,2980),"#edf0eb")
walls()
dimensions()
# Inside each room, offset the finish marks off the wall to keep opening lines visible.
for a,b in [((0,85),(4385,85)),((85,0),(85,390)),((85,2090),(85,3775)),
            ((0,3690),(6275,3690)),((6190,3175),(6190,3775)),
            ((4385,2265),(4475,2265)),((5275,2265),(6275,2265))]:
    segment(a,b,ACCENT,3)
segment((4300,0),(4300,2175),ACCENT,3)
segment((4300,25),(4300,2125),JOIN,2.2,[5,3])
for a,b in [((4560,80),(6190,80)),((4560,80),(4560,2085)),
            ((6190,80),(6190,2085)),((5275,2010),(6190,2010))]:
    segment(a,b,WET,2.7)
label(1810,1510,"С-01 · ОБОИ ПОД ПОКРАСКУ","Комната, сухие стены кухни и прихожая")
label(5350,1050,"ВАННАЯ","Облицовка стен отдельным подбором")
label(5400,3080,"С-01 · ОБОИ","Прихожая")
label(-535,1300,"ЛОДЖИЯ","Вне расчёта")
line((43,185),(72,185),ACCENT,3)
t(83,182,"С-01 · Обои на сухих стенах",10,INK,True)
line((43,161),(72,161),JOIN,2,[5,3])
t(83,158,"Кухонный фартук вдоль ряда 2100 мм. На участке фартука обои заменить облицовкой.",10,INK)
line((43,137),(72,137),WET,3)
t(83,134,"Стены ванной под облицовку. Напольный Glamstone посчитан только на пол.",10,INK)
wrap(43,106,"Над фартуком границы уточнить по верхним шкафам. Молдинги и обои выдержать в одном оттенке после пробного выкраса.",700,9,13)
card(SIDE,654,WALL,"С-01","Inspire «Краска», белые",
     ["Арт. 85560881 · флизелиновые обои под покраску, 145 г/м². Рулон 1,06 × 10 м.",
      "Финиш: моющаяся матовая краска тёплого молочного оттенка. Ориентир для выкраса — Cloud Dancer.",
      "Тон выбирать на образце самих обоев рядом с плиткой и ламинатом."],
     "Каталог «Лемана ПРО», арт. 85560881",WALL_LINK)
t(SIDE,478,"Ориентир закупки",15,INK,True)
wrap(SIDE,455,f"При принятой чистовой высоте {ROUGH_HEIGHT} мм и припуске {TRIM} мм на полосу из рулона получится {STRIPS_PER_ROLL} полноразмерные полосы.",330,10,15)
wrap(SIDE,405,f"Грубый периметр под расчёт {num(sum(WALL_LENGTHS)/1000,1)} м. Считал полосы отдельно по стенам и оставил дверные и оконные участки в запасе: {STRIPS} полоса, {ROLLS} рулонов.",330,10,15)
wrap(SIDE,345,"При желании оставить целый рулон той же партии на будущий ремонт взять восьмой. Перед заказом заменить условную высоту фактической, проверить ширину откосов и посчитать полосы по чистовым стенам.",330,10,15)
line((SIDE,270),(width-43,270),RULE)
t(SIDE,246,"Палитра на плане",11,INK,True)
for i,(fill,caption) in enumerate([(WALL,"Стены · тёплый молочный"),(TILE,"Плитка · бежевый камень"),(OAK,"Ламинат · натуральный дуб")]):
    y=220-i*28
    rect(SIDE,y-4,30,16,fill,"#b9b8ae")
    t(SIDE+42,y,caption,9,MUTED)
t(SIDE,130,"Цветовые плашки условные, без привязки к партии.",8.5,MUTED)
c.showPage()
c.save()
print(RESULT)
