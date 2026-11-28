import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from vcs import Repository, VCSError

class LocalVCSApp:
    def __init__(self,root):
        self.root=root; self.repo=None
        root.title("LocalVCS — локальная система контроля версий"); root.geometry("920x590")
        top=ttk.Frame(root,padding=10); top.pack(fill="x")
        ttk.Button(top,text="Открыть папку",command=self.open_repo).pack(side="left",padx=3)
        ttk.Button(top,text="Создать репозиторий",command=self.init_repo).pack(side="left",padx=3)
        self.path=ttk.Label(top,text="Репозиторий не выбран"); self.path.pack(side="left",padx=10)
        self.branch=ttk.Label(root,text="Ветка: —",padding=10); self.branch.pack(anchor="w")
        pane=ttk.Panedwindow(root,orient="horizontal"); pane.pack(fill="both",expand=True,padx=10,pady=8)
        left=ttk.Frame(pane,padding=5); right=ttk.Frame(pane,padding=5); pane.add(left); pane.add(right)
        ttk.Label(left,text="Состояние файлов").pack(anchor="w")
        self.files=ttk.Treeview(left,columns=("state",),show="tree headings")
        self.files.heading("#0",text="Файл"); self.files.heading("state",text="Состояние")
        self.files.column("#0",width=230); self.files.column("state",width=100)
        self.files.pack(fill="both",expand=True)
        ttk.Button(left,text="Обновить",command=self.refresh).pack(side="left",pady=6)
        ttk.Button(left,text="Коммит",command=self.commit).pack(side="left",padx=4,pady=6)
        ttk.Label(right,text="История коммитов").pack(anchor="w")
        self.history=ttk.Treeview(right,columns=("date","branch","message"),show="headings")
        for c,t,w in [("date","Дата",145),("branch","Ветка",90),("message","Сообщение",350)]:
            self.history.heading(c,text=t); self.history.column(c,width=w)
        self.history.pack(fill="both",expand=True)
        bar=ttk.Frame(right); bar.pack(fill="x",pady=6)
        ttk.Button(bar,text="Создать ветку",command=self.new_branch).pack(side="left")
        ttk.Button(bar,text="Переключить ветку",command=self.checkout).pack(side="left",padx=4)
        ttk.Button(bar,text="Восстановить коммит",command=self.restore).pack(side="left")
    def _need(self):
        if not self.repo: raise VCSError("Сначала откройте или создайте репозиторий.")
    def init_repo(self):
        p=filedialog.askdirectory()
        if p:
            try: self.repo=Repository.init(p); self.after_open()
            except Exception as e: messagebox.showerror("Ошибка",str(e))
    def open_repo(self):
        p=filedialog.askdirectory()
        if p:
            try: self.repo=Repository(p); self.after_open()
            except Exception as e: messagebox.showerror("Ошибка",str(e))
    def after_open(self): self.path.config(text=str(self.repo.root)); self.refresh()
    def refresh(self):
        if not self.repo:return
        self.branch.config(text="Ветка: "+self.repo.current_branch())
        for tree in (self.files,self.history):
            for x in tree.get_children(): tree.delete(x)
        names={"added":"Добавлен","modified":"Изменён","deleted":"Удалён"}
        for state,items in self.repo.status().items():
            for name in items:self.files.insert("","end",text=name,values=(names[state],))
        for c in self.repo.history():
            self.history.insert("","end",iid=c["id"],values=(c["timestamp"][:19].replace("T"," "),c["branch"],c["message"]))
    def commit(self):
        try:
            self._need(); msg=simpledialog.askstring("Коммит","Сообщение коммита:")
            if msg is not None:self.repo.commit(msg); self.refresh()
        except Exception as e:messagebox.showerror("Ошибка",str(e))
    def new_branch(self):
        try:
            self._need(); name=simpledialog.askstring("Ветка","Имя новой ветки:")
            if name:self.repo.create_branch(name); self.refresh()
        except Exception as e:messagebox.showerror("Ошибка",str(e))
    def checkout(self):
        try:
            self._need(); name=simpledialog.askstring("Переключение","Доступны: "+", ".join(self.repo.branches())+"\nИмя ветки:")
            if name:self.repo.checkout(name); self.refresh()
        except Exception as e:messagebox.showerror("Ошибка",str(e))
    def restore(self):
        try:
            self._need(); selected=self.history.selection()
            if not selected:raise VCSError("Выберите коммит в истории.")
            if messagebox.askyesno("Подтверждение","Заменить файлы состоянием выбранного коммита?"):
                self.repo.restore(selected[0]); self.refresh()
        except Exception as e:messagebox.showerror("Ошибка",str(e))
if __name__=="__main__":
    root=tk.Tk(); LocalVCSApp(root); root.mainloop()
