# -*- coding: utf-8 -*-
import os, sqlite3, json, shutil, gzip
from kivy.app import App
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.core.window import Window

KV = r"""
<RTAView>:
    orientation: "vertical"
    spacing: dp(8)
    padding: dp(12)
    canvas.before:
        Color:
            rgba: (0.055, 0.085, 0.13, 1)
        Rectangle:
            pos: self.pos
            size: self.size
    BoxLayout:
        size_hint_y: None
        height: dp(62)
        orientation: "vertical"
        Label:
            text: "[b]R T A[/b]"
            markup: True
            font_size: "25sp"
            color: (0.95, 0.98, 1, 1)
            halign: "left"
            text_size: self.size
        Label:
            text: "HYDRODRIVE | PARTS & STOCK DATABASE"
            font_size: "10sp"
            color: (0.35, 0.82, 0.73, 1)
            halign: "left"
            text_size: self.size
            size_hint_y: None
            height: dp(18)
    BoxLayout:
        size_hint_y: None
        height: dp(48)
        spacing: dp(6)
        TextInput:
            id: part_input
            hint_text: "PART No."
            multiline: False
            font_size: "15sp"
            on_text_validate: root.search()
        TextInput:
            id: stock_input
            hint_text: "STOCK No."
            multiline: False
            font_size: "15sp"
            on_text_validate: root.search()
    BoxLayout:
        size_hint_y: None
        height: dp(44)
        spacing: dp(6)
        Button:
            text: "جستجو"
            on_release: root.search()
        Button:
            text: "پاک کردن"
            size_hint_x: .7
            on_release: root.clear_search()
    Label:
        id: status
        text: "برای جستجو پارت نامبر یا استاک نامبر را وارد کنید."
        size_hint_y: None
        height: dp(30)
        font_size: "12sp"
    ScrollView:
        do_scroll_x: False
        GridLayout:
            id: results
            cols: 1
            spacing: dp(8)
            size_hint_y: None
            height: self.minimum_height
    Button:
        text: "+ ثبت کالای جدید"
        size_hint_y: None
        height: dp(48)
        on_release: root.edit_item()
"""

class RTAView(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.app = App.get_running_app()
        self.show_count()

    def show_count(self):
        n = self.app.db.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        self.ids.status.text = f"بانک اطلاعاتی آماده است • {n:,} رکورد"

    def search(self):
        p, s = self.ids.part_input.text.strip(), self.ids.stock_input.text.strip()
        if not p and not s:
            self.show_count(); return
        clauses, args = [], []
        if p: clauses.append("part_no LIKE ?"); args.append("%"+p+"%")
        if s: clauses.append("stock_no LIKE ?"); args.append("%"+s+"%")
        rows = self.app.db.execute("SELECT * FROM items WHERE "+" AND ".join(clauses)+" ORDER BY id LIMIT 500", args).fetchall()
        self.ids.results.clear_widgets()
        self.ids.status.text = f"{len(rows):,} نتیجه؛ حداکثر ۵۰۰ مورد"
        for r in rows:
            text = f"PART: {r['part_no'] or '—'}  |  STOCK: {r['stock_no'] or '—'}\n{r['description'] or r['description_fa'] or 'بدون شرح'}"
            b = Button(text=text, size_hint_y=None, height=dp(76), halign="left", valign="middle",
                       text_size=(Window.width-dp(48), None), font_size="13sp")
            b.bind(on_release=lambda inst, row=r: self.show_detail(row))
            self.ids.results.add_widget(b)

    def clear_search(self):
        self.ids.part_input.text = ""; self.ids.stock_input.text = ""
        self.ids.results.clear_widgets(); self.show_count()

    def show_detail(self, r):
        data = json.loads(r["row_data_json"] or "{}")
        lines = [f"PART No.: {r['part_no'] or ''}", f"STOCK No.: {r['stock_no'] or ''}",
                 f"DESCRIPTION: {r['description'] or ''}", f"شرح کالا: {r['description_fa'] or ''}",
                 f"Sheet: {r['source_sheet']} | Excel row: {r['source_row']}", "", "اطلاعات کامل ردیف:"]
        lines += [f"{k}: {v}" for k,v in data.items() if str(v).strip()]
        box=BoxLayout(orientation="vertical",spacing=dp(8),padding=dp(10))
        sc=ScrollView()
        lab=Label(text="\n".join(lines),size_hint_y=None,halign="left",valign="top",color=(.08,.12,.18,1))
        lab.bind(width=lambda i,w:setattr(i,"text_size",(w-dp(12),None)))
        lab.bind(texture_size=lambda i,v:setattr(i,"height",v[1]+dp(20)))
        sc.add_widget(lab); box.add_widget(sc)
        buttons=BoxLayout(size_hint_y=None,height=dp(44),spacing=dp(6))
        eb=Button(text="ویرایش"); cb=Button(text="بستن")
        buttons.add_widget(eb);buttons.add_widget(cb);box.add_widget(buttons)
        pop=Popup(title="جزئیات قطعه",content=box,size_hint=(.94,.88))
        eb.bind(on_release=lambda *_:(pop.dismiss(),self.edit_item(r)))
        cb.bind(on_release=pop.dismiss);pop.open()

    def edit_item(self, row=None):
        fields=[("part_no","PART No."),("stock_no","STOCK No."),
                ("description","DESCRIPTION"),("description_fa","شرح کالا")]
        box=BoxLayout(orientation="vertical",spacing=dp(6),padding=dp(12)); inputs={}
        for key,label in fields:
            box.add_widget(Label(text=label,size_hint_y=None,height=dp(20),color=(.1,.1,.1,1)))
            inp=TextInput(text=(row[key] or "") if row else "",multiline=False,size_hint_y=None,height=dp(42))
            inputs[key]=inp;box.add_widget(inp)
        bar=BoxLayout(size_hint_y=None,height=dp(44),spacing=dp(6))
        save=Button(text="ذخیره");cancel=Button(text="انصراف")
        bar.add_widget(save);bar.add_widget(cancel);box.add_widget(bar)
        pop=Popup(title="ثبت / ویرایش قطعه",content=box,size_hint=(.95,.85))
        def commit(*_):
            part,stock=inputs["part_no"].text.strip(),inputs["stock_no"].text.strip()
            if not part and not stock:
                self.ids.status.text="حداقل یکی از شماره‌ها لازم است.";return
            desc,fa=inputs["description"].text.strip(),inputs["description_fa"].text.strip()
            data={}
            if row:
                try:data=json.loads(row["row_data_json"] or "{}")
                except:pass
            data.update({"PART No.":part,"STOCK No.":stock,"DESCRIPTION":desc,"شرح کالا":fa})
            if row:
                self.app.db.execute("""UPDATE items SET part_no=?,stock_no=?,description=?,description_fa=?,row_data_json=? WHERE id=?""",
                    (part,stock,desc,fa,json.dumps(data,ensure_ascii=False),row["id"]))
            else:
                self.app.db.execute("""INSERT INTO items(source_sheet,source_row,part_no,stock_no,description,description_fa,row_data_json)
                    VALUES('MANUAL',0,?,?,?,?,?)""",(part,stock,desc,fa,json.dumps(data,ensure_ascii=False)))
            self.app.db.commit();pop.dismiss()
            if self.ids.part_input.text.strip() or self.ids.stock_input.text.strip():self.search()
            else:self.show_count()
            self.ids.status.text="اطلاعات ذخیره شد."
        save.bind(on_release=commit);cancel.bind(on_release=pop.dismiss);pop.open()

class RTAApp(App):
    title="R T A - HYDRODRIVE"
    def build(self):
        dbpath=os.path.join(self.user_data_dir,"R T A.db")
        if not os.path.exists(dbpath):
            bundled=os.path.join(os.path.dirname(__file__),"assets","R T A.db.gz")
            with gzip.open(bundled,"rb") as src, open(dbpath,"wb") as dst:
                shutil.copyfileobj(src,dst)
        self.db=sqlite3.connect(dbpath);self.db.row_factory=sqlite3.Row
        Builder.load_string(KV)
        return RTAView()
    def on_stop(self):
        try:self.db.commit();self.db.close()
        except:pass

if __name__=="__main__":RTAApp().run()
