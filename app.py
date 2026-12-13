import os, io, json, sqlite3, uuid, mimetypes
from datetime import date, datetime
from pathlib import Path
import pandas as pd
import qrcode
import boto3
from botocore.exceptions import BotoCoreError, ClientError
import streamlit as st
from dotenv import load_dotenv
from blockchain import register_on_chain, transfer_on_chain, confirm_on_chain, chain_status

load_dotenv()
BASE = Path(__file__).parent
DB = BASE / 'data' / 'agri.db'
QR_DIR = BASE / 'generated_qr'
UPLOAD_DIR = BASE / 'uploads'
QR_DIR.mkdir(exist_ok=True); UPLOAD_DIR.mkdir(exist_ok=True); DB.parent.mkdir(exist_ok=True)
st.set_page_config(page_title='AgriSolutions | BFE Prototype', page_icon='🌾', layout='wide')

# ---------- Database ----------
def conn():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with conn() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS batches(
          batch_id TEXT PRIMARY KEY, farmer TEXT NOT NULL, crop TEXT NOT NULL,
          quantity REAL NOT NULL, unit TEXT NOT NULL, harvest_date TEXT NOT NULL,
          farm_location TEXT NOT NULL, current_owner TEXT NOT NULL, status TEXT NOT NULL,
          image_path TEXT, document_path TEXT, chain_tx TEXT, chain_status TEXT NOT NULL DEFAULT 'Local only',
          created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(
          id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id TEXT NOT NULL, event_type TEXT NOT NULL,
          actor TEXT NOT NULL, location TEXT, notes TEXT, tx_hash TEXT, event_time TEXT NOT NULL,
          FOREIGN KEY(batch_id) REFERENCES batches(batch_id));
        CREATE TABLE IF NOT EXISTS orders(
          order_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, buyer TEXT NOT NULL,
          quantity REAL NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS files(
          id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id TEXT NOT NULL, filename TEXT NOT NULL,
          local_path TEXT NOT NULL, storage_ref TEXT NOT NULL, created_at TEXT NOT NULL);
        ''')
init_db()

def all_batches():
    with conn() as c: return pd.read_sql_query('SELECT * FROM batches ORDER BY created_at DESC', c)
def get_batch(batch_id):
    with conn() as c: return c.execute('SELECT * FROM batches WHERE batch_id=?', (batch_id,)).fetchone()
def events_for(batch_id):
    with conn() as c: return pd.read_sql_query('SELECT event_time AS Time, event_type AS Event, actor AS Actor, location AS Location, notes AS Notes, tx_hash AS "Transaction hash" FROM events WHERE batch_id=? ORDER BY id', c, params=(batch_id,))
def add_event(batch_id, typ, actor, location='', notes='', tx=''):
    with conn() as c: c.execute('INSERT INTO events(batch_id,event_type,actor,location,notes,tx_hash,event_time) VALUES(?,?,?,?,?,?,?)', (batch_id,typ,actor,location,notes,tx,datetime.now().isoformat(timespec='seconds')))
def qr_bytes(batch_id):
    img=qrcode.make(f'AGRISOLUTIONS-BATCH:{batch_id}')
    b=io.BytesIO(); img.save(b, format='PNG'); return b.getvalue()
def show_tx(tx, label='Transaction hash'):
    if tx:
        st.caption(label)
        st.code(tx, language='text')


def save_uploaded(file, prefix):
    if not file: return ''
    safe = ''.join(ch for ch in file.name if ch.isalnum() or ch in '._-')[:90]
    name=f'{prefix}_{uuid.uuid4().hex[:8]}_{safe}'
    path=UPLOAD_DIR/name
    path.write_bytes(file.getvalue())
    return str(path.relative_to(BASE))

st.title('🌾 AgriSolutions')
st.caption('Blockchain-Based Agricultural Supply Chain Transparency | BFE Lab Prototype')
status = chain_status()
if status.get('connected'):
    st.success(f"Ganache local blockchain connected · Chain ID {status.get('chain_id', 'unknown')}")
    if status.get('message'):
        st.caption(status['message'])
else:
    st.warning('Ganache is not connected. Start Ganache Desktop and check the RPC URL in your .env file.')

pages = ['Dashboard','1. Farmer Registration','2. Batch & QR','3. Blockchain Ledger','4. Cloud Storage','5. AI Forecasting','6. Buyer Orders','7. Logistics Tracking','8. Smart Contracts','9. Consumer Traceability']
page = st.sidebar.radio('Project modules', pages)

if page == 'Dashboard':
    df=all_batches()
    with conn() as c:
        order_count=c.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
        delivered=c.execute("SELECT COUNT(*) FROM batches WHERE status='Delivered'").fetchone()[0]
        event_count=c.execute('SELECT COUNT(*) FROM events').fetchone()[0]
    a,b,c,d=st.columns(4); a.metric('Crop batches',len(df)); b.metric('Buyer orders',order_count); c.metric('Delivered batches',delivered); d.metric('Supply-chain events',event_count)
    st.subheader('Recent batches')
    if df.empty: st.warning('No batches yet. Open Farmer Registration to create your first batch.')
    else: st.dataframe(df[['batch_id','farmer','crop','quantity','unit','current_owner','status','chain_status','created_at']], use_container_width=True, hide_index=True)
    st.subheader('Nine-phase workflow')
    st.markdown('Farmer registration → Batch ID/QR → Blockchain record → File storage → Forecast → Buyer order → Logistics → Delivery confirmation → Consumer verification')

elif page == '1. Farmer Registration':
    st.header('Phase 1 — Farmer Registration')
    with st.form('farmer_form', clear_on_submit=True):
        farmer=st.text_input('Farmer name', 'Demo Farmer')
        crop=st.selectbox('Crop type',['Tomato','Onion','Rice','Wheat','Potato','Mango','Other'])
        if crop=='Other': crop=st.text_input('Enter crop name')
        c1,c2=st.columns(2); quantity=c1.number_input('Quantity', min_value=0.1, value=100.0, step=1.0); unit=c2.selectbox('Unit',['kg','quintal','tonne'])
        harvest=st.date_input('Harvest date', value=date.today())
        location=st.text_input('Farm location','Nashik, Maharashtra')
        image=st.file_uploader('Crop image (optional)', type=['png','jpg','jpeg','webp'])
        doc=st.file_uploader('Certificate / supporting document (optional)', type=['pdf','png','jpg','jpeg'])
        submitted=st.form_submit_button('Register crop batch', type='primary')
    if submitted:
        if not farmer.strip() or not crop.strip() or not location.strip(): st.error('Please fill farmer, crop and location.')
        else:
            batch_id='AG-'+datetime.now().strftime('%y%m%d')+'-'+uuid.uuid4().hex[:6].upper()
            image_path=save_uploaded(image,batch_id); doc_path=save_uploaded(doc,batch_id)
            tx,chain_msg=register_on_chain(batch_id,crop,float(quantity),farmer)
            c=conn(); c.execute('INSERT INTO batches(batch_id,farmer,crop,quantity,unit,harvest_date,farm_location,current_owner,status,image_path,document_path,chain_tx,chain_status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (batch_id,farmer.strip(),crop.strip(),float(quantity),unit,str(harvest),location.strip(),farmer.strip(),'Registered',image_path,doc_path,tx,chain_msg,datetime.now().isoformat(timespec='seconds'))); c.commit(); c.close()
            add_event(batch_id,'Batch registered',farmer,location,f'{quantity} {unit} of {crop}',tx or '')
            st.session_state['new_batch']=batch_id
            st.success(f'Batch created: {batch_id}')
            st.info(chain_msg)
            st.download_button('Download batch QR code',qr_bytes(batch_id),file_name=f'{batch_id}.png',mime='image/png')
            if tx: show_tx(tx, 'Ganache transaction hash')

elif page == '2. Batch & QR':
    st.header('Phase 2 — Batch Creation and QR Codes')
    df=all_batches()
    if df.empty: st.warning('Register a batch first.'); st.stop()
    chosen=st.selectbox('Select batch',df.batch_id.tolist())
    r=get_batch(chosen); st.write({k:r[k] for k in ['batch_id','crop','quantity','unit','farmer','harvest_date','farm_location','current_owner','status']})
    st.image(qr_bytes(chosen),width=230,caption='Scan with a phone or use the batch ID in Consumer Traceability.')
    st.download_button('Download QR PNG',qr_bytes(chosen),file_name=f'{chosen}.png',mime='image/png')
    st.caption('The QR encodes a batch identifier, not a publicly hosted URL. This is appropriate for a local lab demo; public scanning requires a deployed consumer page URL.')

elif page == '3. Blockchain Ledger':
    st.header('Phase 3 — Blockchain Registration')
    st.write('Batch details are stored in SQLite, and successful registrations are also recorded by the AgriSupplyChain smart contract on your local Ganache blockchain.')
    df=all_batches()
    if not df.empty:
        st.dataframe(df[['batch_id','crop','chain_status','chain_tx']],use_container_width=True,hide_index=True)
        for _,r in df.iterrows():
            if r.chain_tx:
                st.markdown(f"**{r.batch_id} — Ganache transaction**")
                st.code(r.chain_tx, language='text')
    st.code('Network: Ganache local development blockchain\nRPC: http://127.0.0.1:7545\nChain ID: 1337', language='text')
    st.warning('Never put your wallet private key in source code or share it. Use a dedicated test wallet only.')

elif page == '4. Cloud Storage':
    st.header('Phase 4 — AWS S3 Cloud Storage')
    st.write('Upload crop images or supporting documents to your private Amazon S3 bucket. Each S3 reference is associated with the selected batch in SQLite.')
    df = all_batches()
    if df.empty:
        st.warning('Register a batch first.')
        st.stop()

    bucket = os.getenv('S3_BUCKET_NAME', 'agri-s3-solutions').strip()
    region = os.getenv('AWS_REGION', '').strip() or None
    chosen = st.selectbox('Batch', df.batch_id.tolist(), key='cloud_batch')
    st.write(f'**S3 bucket:** `{bucket}`')
    st.write(f'**Selected batch:** `{chosen}`')
    files_to_upload = st.file_uploader(
        'Choose crop images / certificates to upload to S3',
        type=['png', 'jpg', 'jpeg', 'webp', 'pdf'],
        accept_multiple_files=True,
        key='s3_batch_upload'
    )
    if st.button('Upload selected files to AWS S3', type='primary', disabled=not files_to_upload):
        if not bucket:
            st.error('Set S3_BUCKET_NAME in your .env file.')
        else:
            try:
                # boto3 reads AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY from the environment.
                s3 = boto3.client('s3', region_name=region)
                uploaded_count = 0
                for uploaded in files_to_upload:
                    safe_name = ''.join(ch for ch in uploaded.name if ch.isalnum() or ch in '._-')[:100] or 'upload.bin'
                    key = f'batches/{chosen}/{uuid.uuid4().hex[:8]}_{safe_name}'
                    content_type = uploaded.type or mimetypes.guess_type(safe_name)[0] or 'application/octet-stream'
                    s3.put_object(Bucket=bucket, Key=key, Body=uploaded.getvalue(), ContentType=content_type)
                    storage_ref = f's3://{bucket}/{key}'
                    # Keep a local copy as a backup, while S3 is the cloud-storage destination.
                    local_name = f'{chosen}_{uuid.uuid4().hex[:8]}_{safe_name}'
                    local_path = UPLOAD_DIR / local_name
                    local_path.write_bytes(uploaded.getvalue())
                    with conn() as c:
                        c.execute(
                            'INSERT INTO files(batch_id, filename, local_path, storage_ref, created_at) VALUES(?,?,?,?,?)',
                            (chosen, safe_name, str(local_path.relative_to(BASE)), storage_ref,
                             datetime.now().isoformat(timespec='seconds'))
                        )
                    uploaded_count += 1
                st.success(f'Successfully uploaded {uploaded_count} file(s) to S3 and recorded their references.')
            except (BotoCoreError, ClientError, OSError, ValueError) as e:
                st.error(f'S3 upload failed: {e}')
                st.caption('Check the bucket name, AWS region, IAM permissions (s3:PutObject), and AWS credentials in your local .env / AWS credential configuration.')
            except Exception as e:
                st.error(f'Unexpected upload error: {e}')

    with conn() as c:
        rows = c.execute(
            'SELECT filename, local_path, storage_ref, created_at FROM files WHERE batch_id=? ORDER BY id DESC',
            (chosen,)
        ).fetchall()
    st.subheader('Stored file references')
    if rows:
        st.dataframe([dict(x) for x in rows], use_container_width=True, hide_index=True)
    else:
        st.info('No S3 file references recorded for this batch yet.')
    st.caption('S3 objects remain private unless you explicitly configure access. The app stores s3:// references; it does not make files publicly accessible.')

elif page == '5. AI Forecasting':
    st.header('Phase 5 — Basic AI/ML Forecasting')
    st.write('A small regression model estimates a future price from sample historical prices. Replace demo values with a reliable market-price dataset before treating results as meaningful.')
    demo=pd.DataFrame({'day':[1,2,3,4,5,6,7,8,9,10], 'price_per_kg':[22,23,21,25,24,26,27,25,28,29]})
    st.dataframe(demo,use_container_width=True,hide_index=True)
    horizon=st.slider('Forecast horizon (days ahead)',1,14,3)
    try:
        from sklearn.linear_model import LinearRegression
        model=LinearRegression().fit(demo[['day']],demo['price_per_kg'])
        pred=float(model.predict(pd.DataFrame({'day':[int(demo.day.max())+horizon]}))[0])
        st.metric(f'Illustrative price estimate in {horizon} days',f'₹{max(0,pred):.2f}/kg')
        st.caption('Demonstration only: this uses a tiny illustrative dataset, not live market data. Do not use for actual trading or farm decisions.')
        st.line_chart(demo.set_index('day')['price_per_kg'])
    except Exception as e: st.error(f'ML dependency error: {e}')
    uploaded=st.file_uploader('Optional: upload your own CSV with columns day, price_per_kg',type=['csv'])
    if uploaded:
        try:
            real=pd.read_csv(uploaded)
            if {'day','price_per_kg'}.issubset(real.columns) and len(real)>=3:
                m=__import__('sklearn.linear_model',fromlist=['LinearRegression']).LinearRegression().fit(real[['day']],real['price_per_kg'])
                st.success(f"Forecast from uploaded data: ₹{float(m.predict(pd.DataFrame({'day':[int(real.day.max())+horizon]}))[0]):.2f}/kg")
            else: st.error('CSV must contain day and price_per_kg columns and at least 3 rows.')
        except Exception as e: st.error(str(e))

elif page == '6. Buyer Orders':
    st.header('Phase 6 — Buyer Orders')
    df=all_batches(); available=df[df.status.isin(['Registered','In transit'])] if not df.empty else df
    if available.empty: st.info('No batches available for ordering. Register a batch first.')
    else:
        with st.form('order_form'):
            chosen=st.selectbox('Crop batch',available.batch_id.tolist())
            buyer=st.text_input('Buyer name','Demo Buyer')
            qty=st.number_input('Quantity requested',min_value=0.1,value=1.0,step=1.0)
            submit=st.form_submit_button('Place buyer order',type='primary')
        if submit:
            r=get_batch(chosen)
            if qty>float(r['quantity']): st.error('Requested quantity exceeds this batch quantity.')
            elif not buyer.strip(): st.error('Enter buyer name.')
            else:
                oid='ORD-'+uuid.uuid4().hex[:8].upper()
                with conn() as c: c.execute('INSERT INTO orders(order_id,batch_id,buyer,quantity,status,created_at) VALUES(?,?,?,?,?,?)',(oid,chosen,buyer,qty,'Placed',datetime.now().isoformat(timespec='seconds')))
                add_event(chosen,'Buyer order placed',buyer,r['farm_location'],f'Order {oid}: {qty} {r["unit"]}')
                st.success(f'Order placed: {oid}')
    with conn() as c: orders=pd.read_sql_query('SELECT * FROM orders ORDER BY created_at DESC',c)
    if not orders.empty: st.subheader('Orders'); st.dataframe(orders,use_container_width=True,hide_index=True)

elif page == '7. Logistics Tracking':
    st.header('Phase 7 — Logistics Tracking')
    df=all_batches()
    if df.empty: st.warning('Register a batch first.'); st.stop()
    chosen=st.selectbox('Batch',df.batch_id.tolist(),key='log_batch'); r=get_batch(chosen)
    with st.form('log_form'):
        actor=st.text_input('Updated by','Demo Transporter')
        stage=st.selectbox('Shipment stage',['Picked up','In transit','At distribution centre','Out for delivery','Delivered'])
        location=st.text_input('Current location',r['farm_location'])
        notes=st.text_input('Notes','Manual demo update')
        submit=st.form_submit_button('Record shipment update',type='primary')
    if submit:
        tx=''
        if stage=='Delivered': tx,msg=confirm_on_chain(chosen,actor); st.info(msg)
        with conn() as c:
            c.execute('UPDATE batches SET status=?, current_owner=? WHERE batch_id=?', (stage if stage!='Picked up' else 'In transit',actor,chosen))
            if stage=='Delivered': c.execute("UPDATE batches SET status='Delivered' WHERE batch_id=?",(chosen,))
        add_event(chosen,'Shipment: '+stage,actor,location,notes,tx or '')
        st.success('Shipment update recorded.')
    st.subheader('Shipment history'); st.dataframe(events_for(chosen),use_container_width=True,hide_index=True)
    st.caption('GPS is simulated through manual location entry. Live GPS requires a device or tracking API integration.')

elif page == '8. Smart Contracts':
    st.header('Phase 8 — Smart Contracts and Test Payment')
    df=all_batches()
    if df.empty: st.warning('Register a batch first.'); st.stop()
    chosen=st.selectbox('Batch',df.batch_id.tolist(),key='contract_batch'); r=get_batch(chosen)
    st.write(f"Current status: **{r['status']}** · Current owner: **{r['current_owner']}**")
    with st.form('transfer_form'):
        new_owner=st.text_input('Transfer to buyer / next owner')
        transfer_note=st.text_input('Transfer note','Ownership transfer for demonstration')
        transfer=st.form_submit_button('Transfer batch',type='primary')
    if transfer:
        if not new_owner.strip(): st.error('Enter the new owner.')
        else:
            tx,msg=transfer_on_chain(chosen,new_owner.strip())
            with conn() as c: c.execute('UPDATE batches SET current_owner=?, status=? WHERE batch_id=?',(new_owner.strip(),'In transit',chosen))
            add_event(chosen,'Ownership transferred',new_owner.strip(),r['farm_location'],transfer_note,tx or '')
            st.success('Transfer action processed in the app.'); st.info(msg)
            if tx: show_tx(tx, 'Ganache transaction hash')
    st.divider()
    st.subheader('Delivery confirmation')
    if st.button('Confirm delivery and record test payment status'):
        tx,msg=confirm_on_chain(chosen,r['current_owner'])
        with conn() as c: c.execute("UPDATE batches SET status='Delivered' WHERE batch_id=?",(chosen,))
        add_event(chosen,'Delivery confirmed / test payment status recorded',r['current_owner'],r['farm_location'],'No real money transferred.',tx or '')
        st.success('Delivery confirmation recorded.'); st.info(msg)
    st.caption('The sample contract records delivery status only; it does not transfer real funds. Use a test-token escrow contract if an actual on-chain test payment is required.')

elif page == '9. Consumer Traceability':
    st.header('Phase 9 — Consumer Transparency')
    df=all_batches()
    if df.empty: st.warning('No batches registered yet.'); st.stop()
    batch_id=st.text_input('Enter batch ID from the QR code',value=st.query_params.get('batch_id',''))
    if st.button('Verify batch',type='primary'):
        st.session_state['verify_batch']=batch_id.strip()
    chosen=st.session_state.get('verify_batch','')
    if chosen:
        r=get_batch(chosen)
        if not r: st.error('Batch not found. Check the batch ID.')
        else:
            st.subheader(f"Batch {r['batch_id']}")
            c1,c2,c3=st.columns(3); c1.metric('Crop',r['crop']); c2.metric('Quantity',f"{r['quantity']} {r['unit']}"); c3.metric('Status',r['status'])
            st.write('**Farm origin:**',r['farm_location']); st.write('**Farmer:**',r['farmer']); st.write('**Harvest date:**',r['harvest_date']); st.write('**Current owner:**',r['current_owner'])
            if r['chain_tx']:
                st.markdown('**Blockchain registration:** Confirmed on the local Ganache blockchain')
                st.code(r['chain_tx'], language='text')
            else: st.warning('No blockchain transaction hash is recorded for this batch; its registration is local-only.')
            st.subheader('Recorded journey'); st.dataframe(events_for(chosen),use_container_width=True,hide_index=True)
            st.download_button('Download QR code',qr_bytes(chosen),file_name=f'{chosen}.png',mime='image/png')

st.sidebar.divider()
st.sidebar.caption('BFE academic prototype · Ganache local blockchain · No real payments are processed.')
