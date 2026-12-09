def train_torch_checkpoint(texts,labels,path='artifacts/models/ticket_torch.pt',epochs=5):
    import torch
    from torch import nn
    from torch.utils.data import Dataset,DataLoader
    from collections import Counter
    from pathlib import Path
    vocab={'<pad>':0,'<unk>':1}
    for t in texts:
        for w in t.lower().split(): vocab.setdefault(w,len(vocab))
    classes={v:i for i,v in enumerate(sorted(set(labels)))}
    class DS(Dataset):
        def __len__(self): return len(texts)
        def __getitem__(self,i):
            ids=[vocab.get(w,1) for w in texts[i].lower().split()[:40]] or [1]; return torch.tensor(ids+[0]*(40-len(ids))),torch.tensor(classes[labels[i]])
    class Net(nn.Module):
        def __init__(self): super().__init__(); self.emb=nn.Embedding(len(vocab),32,padding_idx=0); self.fc=nn.Sequential(nn.Linear(32,32),nn.ReLU(),nn.Linear(32,len(classes)))
        def forward(self,x): return self.fc(self.emb(x).mean(1))
    loader=DataLoader(DS(),batch_size=16,shuffle=True); model=Net(); opt=torch.optim.AdamW(model.parameters(),lr=.002); loss=nn.CrossEntropyLoss()
    for _ in range(epochs):
        for x,y in loader: opt.zero_grad(); l=loss(model(x),y); l.backward(); opt.step()
    Path(path).parent.mkdir(parents=True,exist_ok=True); torch.save({'state_dict':model.state_dict(),'vocab':vocab,'classes':classes},path); return path
