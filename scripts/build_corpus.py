import sys
from pathlib import Path as _P
sys.path.insert(0,str(_P(__file__).resolve().parents[1]))
from pathlib import Path
from docx import Document
from reportlab.pdfgen import canvas
root=Path('data/corpus'); root.mkdir(parents=True,exist_ok=True)
subjects=['Employee onboarding','Annual leave policy','Information security','Password standards','Customer refund policy','Sales discount approval','Expense reimbursement','Remote work guidelines','Incident response','Data retention']
for i in range(55):
    topic=subjects[i%len(subjects)]; text=f"{topic} - Internal Knowledge Note {i+1}. Employees should follow the approved {topic.lower()} workflow. Requests must be documented, reviewed by the responsible manager, and handled according to company policy. Sensitive customer information must only be accessed for a legitimate business purpose. Escalate exceptions to the relevant department. This note is a synthetic demo policy and is not a real company policy."
    if i%4==0:
        d=Document(); d.add_heading(topic,0); d.add_paragraph(text); d.save(root/f'policy_{i+1:02}.docx')
    elif i%4==1:
        c=canvas.Canvas(str(root/f'policy_{i+1:02}.pdf')); c.drawString(50,780,topic); c.drawString(50,750,text[:120]); c.save()
    elif i%4==2: (root/f'policy_{i+1:02}.txt').write_text(text,encoding='utf-8')
    else: (root/f'policy_{i+1:02}.csv').write_text('section,content\n'+topic+','+text.replace(',',';')+'\n',encoding='utf-8')
print(f'Created {len(list(root.iterdir()))} mixed-format internal demo documents.')
