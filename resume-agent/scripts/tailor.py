from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
import sys,json,copy
def experience_focus(title):
    import re
    for pattern,focus in [
        ('implementation|deployment|onboarding','Implementation & Process Validation'),
        ('business analyst|business systems|process analyst','Business Analysis & Process Mapping'),
        ('data analyst|analytics|reporting|business intelligence','Data Validation & Dashboard Development'),
        ('consultant|solutions|sales engineer','Solution Demonstrations & Workshops'),
        ('project|program|operations','Project & Stakeholder Coordination'),
        ('ai |artificial intelligence|automation','AI Evaluation & Workflow Automation'),
        ('erp|sap','ERP Transformation & Process Design')]:
        if re.search(pattern,title.lower()):return focus+' | '+candidate['official_title']
    return 'Process Analysis & Stakeholder Coordination | '+candidate['official_title']

base=Path(__file__).resolve().parents[1]/"assets/base.docx"
part="word/document.xml"
w="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
with ZipFile(base) as z:
    root=E.fromstring(z.read(part))
    fields={}
    for i,p in enumerate(root.find(w+"body").findall(w+"p")):
        for j,t in enumerate(p.iter(w+"t")):
            key=f"{i}.{j}"
            if (i in (7,8,9,10,11,12,14,15,17,18,20,21) or (i==4 and 4<=j<=8)) and t.text and t.text.strip() and t.text.strip()!="TECHNICAL SKILLS":
                fields[key]=t
            if len(sys.argv)==1:
                print(key if key in fields else "-",repr(t.text))
    if len(sys.argv)==1: sys.exit()
    edits=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    title=edits.pop("target_title").strip()
    extra=edits.pop("extra",None) or {}
    if not title or not title.isprintable():
        raise ValueError("Expected a single-line target title")
    current=root.find(w+"body").findall(w+"p")[6]
    candidate=json.loads((base.parent/'candidate.local.json').read_text(encoding='utf-8-sig'))
    label=next(t for t in current.iter(w+"t") if t.text==candidate['master_role'])
    label.text=experience_focus(title)
    header=root.find(w+"body").find(w+"p")
    run=E.SubElement(header,w+"r")
    props=E.SubElement(run,w+"rPr")
    E.SubElement(props,w+"rFonts",{w+"ascii":"Times New Roman",w+"hAnsi":"Times New Roman"})
    E.SubElement(props,w+"b")
    E.SubElement(props,w+"sz",{w+"val":"22"})
    E.SubElement(run,w+"br")
    E.SubElement(run,w+"t").text=title
    for k,v in edits.items():
        if not v.strip() or len(v.splitlines())!=1 or any(c in v for c in "\r\n\t"): raise ValueError(k)
        fields[k].text=v
    # Match the first bullet's text size to the others, then add extra bullets after an employer's last one.
    paras=root.find(w+"body").findall(w+"p")
    for tag in ("sz","szCs"):
        for el in paras[7].iter(w+tag): el.set(w+"val",next(paras[8].iter(w+tag)).get(w+"val"))
    for k,lines in extra.items():
        if int(k) not in (12,15,18,21): raise ValueError("Extra bullets go after 12, 15, 18 or 21")
        last=paras[int(k)]
        for v in lines:
            if not v.strip() or len(v.splitlines())!=1 or any(c in v for c in "\r\n\t"): raise ValueError(k)
            new=copy.deepcopy(paras[int(k)])
            for a in [a for a in new.attrib if a.endswith(("}paraId","}textId"))]: del new.attrib[a]
            texts=list(new.iter(w+"t"))
            for t in texts: t.text=""
            texts[0].text=v
            last.addnext(new); last=new
    with ZipFile(sys.argv[2],"x") as out:
        for item in z.infolist():
            data=E.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True) if item.filename==part else z.read(item)
            out.writestr(item,data)
