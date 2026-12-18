import pypdfium2 as p,sys
for f,n in zip(sys.argv[1::2],sys.argv[2::2]):
    d=p.PdfDocument(f); print('==',n,len(d))
    for i in range(len(d)):
        t=' | '.join(x.strip() for x in d[i].get_textpage().get_text_range().splitlines() if x.strip()); print(i+1,t[:700])
        d[i].render(scale=1.3).to_pil().save(f'{n}_{i+1}.png')
