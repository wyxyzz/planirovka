from functools import lru_cache
from io import BytesIO
from math import hypot
from pathlib import Path
import json

from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.annotations import Link
import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / 'Квартира 76 — дизайн-проект, плитка 25×60.pdf'
MODEL = json.loads((ROOT/'plan-76-3d-revised.oas.json').read_text(encoding='utf-8-sig'))
FURN = {item['id']: item for item in MODEL['furniture']}
SOURCE = ROOT/'План от застройщика кв 76 (3).pdf'
EOM = ROOT/'Электрика'/'Квартира 76 - электрика и свет v2.pdf'
TILE = ROOT/'Отделка'/'Квартира 76 - раскладка и раскрой плитки.pdf'
BATH_TILE = json.loads((ROOT/'Отделка'/'floor-tile-grid.json').read_text(encoding='utf-8'))['bath_walls']
W, H = landscape(A3)
INK, SOFT, LINE, ACCENT = '#282c27', '#59615a', '#dedbd0', '#77563b'
PAPER, PALE, GREEN = '#f9f7f1', '#efebe1', '#415748'
IMAGES = {p.name[:2]: p for p in (ROOT/'Визуализации').glob('*.png')}
LAM_URL = 'https://lemanapro.kz/product/laminat-bubble-dub-katun-33-klass-tolshchina-8-mm-s-faskoy-1596-m-vodostoykost-24-chasa-84868455/'
PANEL_URL = 'https://www.egger.com/en/furniture-interior-design/range/products/compactlaminate'
STANDARD = 'https://protect.gost.ru/sp/changesdetails/d438f64b-92ac-4527-8548-9b68adacfc66'
for font, path in {'Sans':'arial.ttf','Strong':'arialbd.ttf','Display':'georgia.ttf'}.items():
    pdfmetrics.registerFont(TTFont(font, str(Path(r'C:\Windows\Fonts')/path)))


def text(x,y,value,size=12,font='Sans',color=INK,align='left'):
    C.setFont(font,size)
    C.setFillColor(HexColor(color))
    {'left':C.drawString,'right':C.drawRightString,'center':C.drawCentredString}[align](x,y,str(value))


def rect(x,y,w,h,fill,stroke=None):
    C.setFillColor(HexColor(fill))
    C.setStrokeColor(HexColor(stroke or fill))
    C.setLineWidth(.6)
    C.rect(x,y,w,h,stroke=bool(stroke),fill=1)


def line(a,b,color=LINE,width=1,dash=()):
    C.setStrokeColor(HexColor(color))
    C.setLineWidth(width)
    C.setDash(dash)
    C.line(*a,*b)
    C.setDash([])


def paragraph(x,y,value,width,size=12,color=SOFT):
    row=''
    for word in value.split():
        current=(row+' '+word).strip()
        if row and pdfmetrics.stringWidth(current,'Sans',size)>width:
            text(x,y,row,size,color=color)
            y-=size*1.42
            row=word
        else:
            row=current
    if row:
        text(x,y,row,size,color=color)
    return y-size*1.42


def notes(x,y,title,body,width=320):
    text(x,y,title,14,'Strong')
    return paragraph(x,y-23,body,width,12)-23


def head(section,title,sub):
    rect(0,0,W,H,PAPER)
    text(48,H-45,'ЖК «ДРУЖБА»    /    КВАРТИРА 76    /    '+section.upper(),11,'Strong',ACCENT)
    text(48,H-95,title,36,'Display')
    text(49,H-126,sub,12,color=SOFT)
    line((48,H-146),(W-48,H-146))


@lru_cache(maxsize=None)
def picture(code):
    im=Image.open(IMAGES[code]).convert('RGB')
    mem=BytesIO()
    im.save(mem,format='JPEG',quality=92,subsampling=0,optimize=True)
    mem.seek(0)
    return ImageReader(mem)


def image(pic,x,y,w,h,cover=False):
    iw,ih=pic.getSize()
    scale=max(w/iw,h/ih) if cover else min(w/iw,h/ih)
    if cover:
        C.saveState()
        border=C.beginPath()
        border.rect(x,y,w,h)
        C.clipPath(border,stroke=0,fill=0)
    C.drawImage(pic,x+(w-iw*scale)/2,y+(h-ih*scale)/2,iw*scale,ih*scale)
    if cover:
        C.restoreState()


def cover():
    rect(0,0,W,H,PAPER)
    image(picture('01'),468,68,W-516,H-135,True)
    line((49,H-70),(412,H-70),ACCENT,1.5)
    text(49,H-106,'ЖК «ДРУЖБА»  /  БАРНАУЛ',11,'Strong',ACCENT)
    text(48,578,'Эскизный',50,'Display')
    text(48,511,'дизайн-проект',50,'Display')
    text(49,444,'Квартира № 76',25,'Sans')
    paragraph(50,382,'Студия для долгосрочной аренды. Современная классика, тёплые оттенки камня и дуба.',329,16)
    line((50,201),(412,201),ACCENT,.8)
    text(50,169,'ЭСКИЗ ДЛЯ ОБСУЖДЕНИЯ',11,'Strong',ACCENT)
    text(50,146,'08 декабря 2026  /  плитка 25×60',12,color=SOFT)


CHAPTERS = [
    ('Планировка',3,'Исходный план, мебель и сантехника'),
    ('Электрика и свет',6,'Розетки, выключатели, приборы, трассы и коробки'),
    ('Отделка и материалы',10,'Покрытия, откосы, раскладка и ведомость резов'),
    ('Визуализации',15,'Общий вид, жилая зона, санузел и прихожая'),
    ('Размеры и узлы',19,'Обмеры, местные привязки, мебель, инженерия и отделка'),
]


def contents():
    head('Общие данные','Состав проекта','Комплект листов для обсуждения расстановки, отделки и размещения электрики')
    for index,(title,page,desc) in enumerate(CHAPTERS):
        top=647-index*98
        text(50,top,title,21,'Display')
        text(50,top-29,desc,12,color=SOFT)
        text(565,top,f'{page:02d}',21,'Display',ACCENT,'right')
        line((50,top-49),(565,top-49))
    rect(625,183,517,506,'#eee9df')
    text(648,651,'Ключевые решения',23,'Display')
    y=607
    y=notes(649,y,'Спальное место и хранение','Раскладной диван вместо кровати, раздвижной стол на двоих и укороченный шкаф в прихожей. Встроенный холодильник в отдельном пенале.',465)
    y=notes(649,y,'Двери и санузел','Входная дверь открывается на площадку. Дверь ванной у боковой стены, над стиральной машиной оставлена свободная стена.',465)
    y=notes(649,y,'Материалы','Общая плитка 40×40 см в ванной и прихожей. У двери ванной стык заводских кромок. На внутренних откосах входной двери — дубовый декор.',465)
    notes(649,y,'До заказа и монтажа','Подтвердить чистовой проём, калибр плитки, габарит щита, проход перед ним, выводы стояка и характеристики электроввода.',465)
    paragraph(50,135,'Визуализации передают цвет и атмосферу. Размеры, положения оборудования и выбранные артикулы указаны на чертежах и в спецификациях.',1000)


def style_plan(origin,scale):
    x0,y0=origin
    return lambda x,z:(x0+x*scale,y0-z*scale)


def draw_polygon(polygon,at,fill,stroke=None):
    path=C.beginPath()
    for index,p in enumerate(polygon['points']):
        (path.moveTo if index==0 else path.lineTo)(*at(p['x'],-p['y']))
    path.close()
    C.setFillColor(HexColor(fill))
    C.setStrokeColor(HexColor(stroke or fill))
    C.setLineWidth(.55)
    C.drawPath(path,fill=1,stroke=bool(stroke))


def wall_lines(at,apartment=True):
    for wall in MODEL['walls']:
        a,b=wall['from'],wall['to']
        span=hypot(b['x']-a['x'],b['y']-a['y'])

        def at_distance(value):
            return at(a['x']+(b['x']-a['x'])*value/span,-a['y']-(b['y']-a['y'])*value/span)

        start=0
        for o in sorted((o for o in MODEL['openings'] if o['in_wall']==wall['id']), key=lambda p:p['position_along_wall_mm']):
            stop=o['position_along_wall_mm']
            line(at_distance(start),at_distance(stop),INK,1.8)
            start=stop+o['width_mm']
            line(at_distance(stop),at_distance(start),'#869e99' if o['opening_type']=='window' else '#d5c4ae',1,(3,2))
        line(at_distance(start),at_distance(span),INK,1.8)
    if apartment:
        for a,b in MODEL['metadata']['door_leaves']:
            line(at(*a),at(*b),ACCENT,1.2,(5,2))


def dimension(at,a,b,label):
    x,y=at(*a)
    xx,yy=at(*b)
    line((x,y),(xx,yy),'#a39b8a',.65)
    for px,py in ((x,y),(xx,yy)):
        line((px-2,py-3),(px+2,py+3),ACCENT,.65)
    if x==xx:
        C.saveState()
        C.translate(x+13,(y+yy)/2)
        C.rotate(90)
        text(0,0,label,10,'Strong',ACCENT,'center')
        C.restoreState()
    else:
        text((x+xx)/2,y+6,label,10,'Strong',ACCENT,'center')


def plan(at,furniture=False,finish=False):
    fills={'living':'#e8d9c6','kitchen':'#e8d9c6','bath':'#e4e8e2','hall':'#f0e6d5','loggia':'#e5e8e4'}
    for room in MODEL['rooms']:
        fill=fills[room['id']] if finish else '#f0eee8'
        draw_polygon(room['boundary_polygon'],at,fill)
    if furniture:
        for item in FURN.values():
            color='#d7e1d5' if item['in_room']=='bath' else '#e9d9c1'
            draw_polygon(item['footprint'],at,color,'#b6ad9d')
    wall_lines(at)


def badge(p,label,color=GREEN):
    x,y=p
    w=max(23,pdfmetrics.stringWidth(label,'Strong',9)+10)
    rect(x-w/2,y-7,w,14,color)
    text(x,y-3,label,9,'Strong','#ffffff','center')


def source_sheet():
    head('Планировка','Исходный план','Основа проекта — чертёж застройщика. Габариты приведены в миллиметрах.')
    page=pdfium.PdfDocument(SOURCE)[0]
    bitmap=page.render(scale=3).to_pil().convert('RGB')
    clip=bitmap.crop((330,480,2055,1375))
    rect(49,213,738,431,'#ffffff',LINE)
    image(ImageReader(clip),67,237,702,385)
    text(49,185,'Фрагмент исходного плана застройщика',11,color=SOFT)
    text(829,646,'Площади без лоджии',21,'Display')
    rows=[('Жилая зона','11,44'),('Кухня-ниша','5,11'),('Ванная','3,75'),('Прихожая','3,02'),('Всего','23,32')]
    for i,(key,area) in enumerate(rows):
        y=603-i*41
        text(830,y,key,13,'Strong' if i==4 else 'Sans')
        text(1135,y,area+' м²',13,'Strong',GREEN,'right')
        line((830,y-14),(1135,y-14))
    notes(829,347,'Конструктив','В проекте сохранены контуры стен и проёмов застройщика. Направление открывания входной двери уточнено пользователем и показано на следующих листах.',304)
    notes(829,229,'Чистовые размеры','Высота 2650 мм принята для эскиза. Замерить проёмы, готовые стены и глубину откосов.',304)


def furniture_sheet():
    head('Планировка','Мебель и габариты','Основная расстановка · положение мебели и размеры по актуальной 3D-модели')
    at=style_plan((164,599),.092)
    plan(at,True)
    for a,b in [(0,3035),(3035,4385),(4385,6275)]:
        dimension(at,(a,-300),(b,-300),str(b-a))
    dimension(at,(-1260,0),(-1260,3775),'3775')
    dimension(at,(0,4130),(6275,4130),'6275')
    for item in FURN.values():
        p=item['position']
        badge(at(p['x'],-p['y']),item['id'].replace('b','') if item['id']!='03b' else '03')
    text(*at(6950,2780),'На площадку',9,'Strong',ACCENT,'center')
    heading=690
    for title,ids in [('Жилая зона и прихожая',('01','02','03','04','05','06','07','08')),
                      ('Кухня и ванная',('09','10','11','16','12','13','14','15'))]:
        text(837,heading,title,15,'Strong',ACCENT)
        heading-=26
        for ident in ids:
            item=FURN[ident]
            dims=item['dimensions']
            name='Стулья, 2 шт.' if ident=='03' else item['name']
            text(837,heading,ident,10,'Strong',GREEN)
            text(864,heading,name,10.5)
            text(1137,heading,f'{dims["width_mm"]} × {dims["depth_mm"]}',10,'Strong',GREEN,'right')
            line((835,heading-6),(1141,heading-6))
            heading-=22
        heading-=21
    notes(49,174,'Габариты при использовании','Диван до 1800 × 2050 мм в разложенном виде. Стол увеличивается до 1240 × 640 мм. Кухонный ряд 2100 мм, холодильник в отдельном пенале.',695)
    notes(835,178,'Шкаф и щит','Шкаф 1250 мм. До стены щита оставлено 605 мм по плану. Увеличенный план и размеры узла см. на листе 24.',306)


def bath_sheet():
    head('Планировка','Ванная и сантехника','Привязки оборудования на плане · ориентиры для согласования с сантехником')
    scale=.209
    at=style_plan((-742,602),scale)
    west,east,north,south=4475,6275,0,2085
    x,y=at(west,south)
    rect(x,y,(east-west)*scale,(south-north)*scale,'#eae5d9')
    for a,b in [((west,north),(east,north)),((east,north),(east,south)),((east,south),(5275,south)),((west,north),(west,south))]:
        line(at(*a),at(*b),INK,2)
    for ident in ('12','13','14','15'):
        item=FURN[ident]
        draw_polygon(item['footprint'],at,'#d6e1d7','#87968c')
        p=item['position']
        badge(at(p['x'],-p['y']),ident)
    line(at(4475,2175),at(4695,2557),ACCENT,1.3,(5,3))
    line(at(4475,2175),at(5275,2175),'#8ca492',1.4,(4,2))
    dimension(at,(west,-140),(east,-140),'1800')
    dimension(at,(east+110,north),(east+110,south),'2085')
    dimension(at,(4475,2300),(5275,2300),'800')
    text(*at(5730,2225),'ПРИХОЖАЯ',10,'Strong',ACCENT,'center')
    y=631
    for title,body in [
        ('12  Ванна 1700 × 700','Вдоль торцевой стены, экран под ванну уточнить отдельно.'),
        ('13  Стиральная машина 600 × 470','Люк обращён к проходу. Над машиной свободная облицованная стена.'),
        ('14  Тумба 500 × 430','Над раковиной зеркало и светильник Л7. Привязки по мебели сверить с её фактической шириной.'),
        ('15  Компактный унитаз 600 × 370','Положение указано по модели. Проверить привязку к стояку и канализационному выпуску.'),
        ('Дверной проём у боковой стены','Сохранены положение проёма и стык пола. Фактическую ширину проёма подтвердить чистовым обмером.')]:
        y=notes(748,y,title,body,374)


def electrics_sheet():
    head('Электрика','Трассы и потолочные коробки','Координационный лист · привязки коробок в плане и кабельные ориентиры для электрика')
    at=style_plan((156,607),.088)
    plan(at)
    groups={'Р':('#397652',[(6275,3375),(5900,3375),(5900,3120),(3000,3120),(3000,330),(1170,330),(1170,0)]),
            'К':('#9c5837',[(6275,3375),(6040,3375),(6040,3010),(4080,3010),(4080,690),(4385,690)]),
            'Б':('#3e6b96',[(6275,3375),(6160,3375),(6160,2890),(4760,2890),(4760,1930),(4475,1930),(4475,1760)]),
            'Л':('#80548a',[(6275,3375),(5800,3375),(5800,2620),(4870,2620),(4010,2620),(3350,1980),(2030,1980)])}
    for color,points in groups.values():
        for a,b in zip(points,points[1:]):
            line(at(*a),at(*b),color,2)
    for bx,by,label in [(4870,2620,'КР-1'),(4010,2620,'КР-2'),(2030,1980,'КР-3')]:
        badge(at(bx,by),label,'#80548a')
    for key,x,z in [('Р3',1170,0),('К1',4385,690),('Б1',4475,1760),('ЩЭ',6275,3375)]:
        badge(at(x,z),key,'#405343')
    dimension(at,(0,-270),(6275,-270),'6275')
    dimension(at,(-1280,0),(-1280,3775),'3775')
    text(*at(6870,2710),'На площадку',9,'Strong',ACCENT,'center')
    text(816,668,'Медный ВВГнг(А)-LS · ориентиры',16,'Strong',ACCENT)
    for i,(code,desc,sizes) in enumerate([
        ('Р','Розетки комнаты, включая ТВ','3 × 2,5 мм²'),
        ('К','Розетки кухни','3 × 2,5 мм²'),
        ('Б','Отдельная линия стиральной машины','3 × 2,5 мм²'),
        ('Л','Группы освещения','3 × 1,5 мм²'),
        ('К6','Однофазная варочная линия','от 3 × 6 мм²*')]):
        yy=633-i*32
        text(816,yy,code,11,'Strong',groups.get(code,(ACCENT,))[0])
        text(845,yy,desc,10.5)
        text(1139,yy,sizes,10.5,'Strong',GREEN,'right')
        line((816,yy-8),(1140,yy-8))
    paragraph(816,460,'* Вывод и сечение для варочной, духовки и других мощных приборов подтвердить по паспортам, фазности и расчёту.',320,10.5)
    text(816,399,'Предлагаемые коробки на потолке',15,'Strong',ACCENT)
    for i,(code,label,xy) in enumerate([('КР-1','Прихожая / ванная','4870 / 2620'),('КР-2','Кухня','4010 / 2620'),('КР-3','Жилая зона','2030 / 1980')]):
        yy=371-i*24
        text(816,yy,code,10,'Strong','#80548a')
        text(860,yy,label,10)
        text(1140,yy,xy,10,'Strong',GREEN,'right')
    paragraph(816,283,'X вправо, Z вниз от верхнего левого угла комнаты. Координаты в мм. Коробки разместить с доступом для осмотра, например через ревизионный люк.',324,10.5)
    rect(48,73,1094,133,PALE)
    notes(63,179,'Проверка перед монтажом','Лист показывает коридоры трасс, группы и места коробок. Электрик уточняет нагрузку, проводник PE, длину и способ прокладки, защиту, щит и зоны ванной по обмеру.',635)
    text(748,168,'СП 256.1325800.2016 · табл. 15.3, Изм. № 9',10,'Strong',GREEN)
    C.linkURL(STANDARD,(748,165,1140,183))
    text(748,140,'ПУЭ · п. 2.1.23, доступ к соединениям',10,'Strong',GREEN)
    C.linkURL('https://base.garant.ru/3923095/6a3eaa02cea3fe2db1e9b04e275d1439/',(748,137,1140,154))
    paragraph(748,114,'Число жил для цепей проходного управления определить по выбранной схеме.',365,10)


def finish_sheet():
    head('Отделка','Покрытия, стены и откосы','Палитра современной классики · тёплый молочный, бежевый камень, натуральный дуб')
    at=style_plan((154,619),.084)
    plan(at,finish=True)
    for x,z,code in [(1690,1830,'П-02'),(5360,990,'П-01 / С-02'),(5250,2695,'П-01'),(6080,2530,'О-01')]:
        badge(at(x,z),code)
    text(*at(-535,1370),'ЛОДЖИЯ',9,'Strong',SOFT,'center')
    dimension(at,(0,-315),(6275,-315),'6275')
    line(at(4385,2175),at(4385,3775),'#887253',1.7,(5,3))
    notes(48,235,'Привязка покрытий','Ламинат непрерывно в комнате и кухне. Керамогранит в прихожей и ванной. Стык у двери ванной — целыми плитками заводскими кромками. Высоты и тип перехода сверить по месту.',674)
    notes(49,134,'Стены сухих зон','Готовые тёпло-белые флизелиновые обои «Палау» на сухих стенах. Для фартука — матовая плитка Mersey Calacatta. Узлы и комплектующие см. на листах 27–30.',674)
    materials=[
        ('П-01','Гранде 40×40','Пол ванной и прихожей · 89132470 · 5 коробок.', 'https://lemanapro.ru/rooms/kuhonnye-napolnye-pokrytiya/'),
        ('П-02','Quick-Step «Дуб Катунь»','Комната и кухня · 84868455 · ориентир 12 коробок.',LAM_URL),
        ('С-01','KREAFORTA «Палау»','Готовые флизелиновые обои · тёплый белый · 89413544 · предварительно 7 рулонов.', 'https://lemanapro.ru/rooms/otdelochnye-materialy-dlya-domashnego-ofisa/'),
        ('С-02',f'{BATH_TILE["name"]} 25×60',
         f'Стены ванной · {BATH_TILE["article"]} · горизонтально · {BATH_TILE["boxes"]} коробок.',
         BATH_TILE['url']),
        ('О-01','Панель «Дуб альпийский»','МДФ 2600 × 238 × 6 мм · 81977446. Уточнить глубину откосов и цвет по образцу у двери.', 'https://tolyatti.lemanapro.ru/rooms/otdelochnye-materialy-dlya-gostinoy/'),
    ]
    y=666
    for code,name,desc,url in materials:
        text(791,y,code,12,'Strong',ACCENT)
        text(847,y,name,15,'Strong')
        C.linkURL(url,(847,y-3,1139,y+17))
        y=paragraph(847,y-24,desc,288,11)-27
    paragraph(791,174,'О-01 относится к внутренним сухим откосам. Позиции профиля, затирки, силикона и двери приведены в ведомости на листе 29.',349,11)
    text(791,107,'Палитра материалов условна. Оттенок сверить по образцам.',10,color=SOFT)


def paired_views(title,subtitle,views,footer):
    head('Визуализации',title,subtitle)
    for index,(code,caption) in enumerate(views):
        x=48+index*566
        rect(x,203,528,435,PALE)
        image(picture(code),x,203,528,435)
        text(x,170,caption,13,'Strong',ACCENT)
    paragraph(49,113,footer,1040,12)


def overall_views():
    paired_views('Квартира в 3D','Мебель, покрытия и точки электрики на актуальной модели',
                 [('05','Аксонометрия · плитка и электрика'),('06','Вид сверху · привязка к плану')],
                 'Буквы Р, К и Б обозначают розетки и выводы, В — выключатели, Л — светильники, ЩЭ — щит. Шкаф укорочен до 1250 мм, чтобы освободить стену у электрощита.')


def living_views():
    paired_views('Жилая зона и кухня','Концептуальные ракурсы · светлая современная классика',
                 [('01','Вид в сторону лоджии'),('02','Вид от окна на кухню')],
                 'Оттенки и материалы показаны для оценки общей атмосферы. Точный план мебели, положение света и выключателей приведены на технических листах.')


def bathroom_views():
    paired_views('Ванная','Актуальные ракурсы непосредственно из 3D-модели',
                 [('08','Из дверного проёма · ванна и зеркало'),('09','От ванны · дверь у стены и стиральная машина')],
                 'Пол — «Гранде» 40×40. Стены — «Шайн 04» 25×60, горизонтально. Л6.1 и Л6.2 — потолочные споты GU10, Л7 — три сменные лампы GU10 над зеркалом.')


def entrance_views():
    head('Визуализации','Вход и прихожая','Плитка 40×40, светильники, розетки и входная дверь с открыванием на площадку')
    rect(48,139,785,535,PALE)
    image(picture('07'),48,139,785,535)
    y=613
    y=notes(866,y,'Открывание двери','Полотно открывается наружу, на площадку. Положение открытой двери показано на плане.',268)
    y=notes(866,y,'Откосы изнутри','Панель МДФ «Дуб альпийский» 2600 × 238 × 6 мм, артикул 81977446.',268)
    y=notes(866,y,'Электрика у входа','В1 — выключатель, Р5 — розетка. Л5.1 и Л5.2 — потолочные светильники GX53. Щит справа от двери при взгляде из комнаты, на высоте около 1500 мм.',268)
    notes(866,y,'Доступ к щиту','Шкаф 1250 мм, свободный участок стены у щита по плану 605 мм. Габарит щита и доступ проверяются до заказа мебели.',268)
    rect(871,91,81,125,'#e5dfd1',LINE)
    rect(867,90,11,133,'#bb966a')
    rect(945,90,11,133,'#bb966a')
    rect(867,210,89,13,'#bb966a')
    rect(886,91,50,112,'#b9b3a6')
    line((905,147),(893,147),ACCENT,2)
    line((954,191),(972,191),ACCENT)
    text(979,188,'Верх и боковины',11,'Strong')
    paragraph(979,165,'Панель под дуб. Вид из прихожей.',154,10)


SHEETS=[('Обложка',cover),('Состав проекта',contents),('Исходный план',source_sheet),('Мебель и габариты',furniture_sheet),
        ('Ванная и сантехника',bath_sheet),('Розетки, выводы и щит',(EOM,0)),('Светильники и выключатели',(EOM,1)),
        ('Спецификация светильников',(EOM,2)),('Трассы и потолочные коробки',electrics_sheet),('Покрытия, стены и откосы',finish_sheet),
        ('Пол ванной и прихожей',(TILE,0)),('Стены санузла',(TILE,1)),('Оси облицовки стен',None),
        ('Альтернативные раскладки',(TILE,3)),('Квартира в 3D',overall_views),('Жилая зона и кухня',living_views),
        ('Ванная · визуализации',bathroom_views),('Вход и прихожая',entrance_views)]


def make_page(render,number):
    global C
    stream=BytesIO()
    C=Canvas(stream,pagesize=(W,H),pageCompression=1)
    if render:
        render()
    line((48,46),(W-48,46),LINE,.7)
    text(48,25,'КВАРТИРА 76  /  ЭСКИЗ ДЛЯ ОБСУЖДЕНИЯ',8.5,'Strong',SOFT)
    text(W-48,24,f'{number:02d} / {len(SHEETS):02d}',10,'Strong',ACCENT,'right')
    C.save()
    stream.seek(0)
    return PdfReader(stream).pages[0]


def build():
    writer=PdfWriter()
    writer.add_metadata({'/Title':'Квартира 76 — эскизный дизайн-проект','/Subject':'Планировка, электрика, отделка и визуализации'})
    parents={}
    for number,(name,render) in enumerate(SHEETS,1):
        if callable(render):
            writer.add_page(make_page(render,number))
        else:
            original,index=render
            imported=writer.add_blank_page(W,H)
            imported.merge_transformed_page(PdfReader(original).pages[index],Transformation().scale(.954).translate(27,36))
            imported.merge_page(make_page(None,number))
        if number in (1,2):
            writer.add_outline_item(name,number-1)
        else:
            for chapter,start,_ in CHAPTERS:
                if number==start:
                    parents[chapter]=writer.add_outline_item(chapter,number-1)
            chapter=next(title for title,start,_ in reversed(CHAPTERS) if number>=start)
            writer.add_outline_item(name,number-1,parent=parents[chapter])
    for index,(_,target,_) in enumerate(CHAPTERS):
        y=647-index*98
        writer.add_annotation(page_number=1,annotation=Link(rect=(48,y-39,572,y+19),target_page_index=target-1))
    writer.write(OUT)


if __name__=='__main__':
    from revision_details import install_revision
    import sys
    install_revision(sys.modules[__name__])
    build()
