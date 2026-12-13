// SPDX-License-Identifier: GPL-3.0-only
// Included inside pad. Only physical gestures issue a one-time gallery request.
static char request_id[33]{}, title[48]{}, stamp[11]{};
static int number=0,total=0,which=0,visible=0;
static int64_t started=0;
static bool dirty=false,own=false;
static void reset_note() {
    request_id[0]=0; number=total=which=visible=0;
    dirty=own=false; started=0;
}
static void ask(int index) {
    for(int i=0;i<4;++i) snprintf(request_id+i*8,9,"%08lx",(unsigned long)esp_random());
    which=index; until=ms()+120000;
    if(phase==gallery) { number=0; own=false; started=0; mine={}; answer={}; }
    repaint();
}
static void replay() {
    started=ms(); visible=1; until=started+120000;
    repaint();
}
static void advance(int64_t now) {
    if(dirty) {
        dirty=false;
        if(phase==gallery && number) replay();
        else repaint();
    }
    if(phase!=gallery || !started) return;
    int count=own?mine.count:answer.count;
    int n=std::min(count,1+int((now-started)*count/1800));
    if(n>visible) { visible=n; repaint(); }
    if(visible>=count) started=0;
}
static esp_err_t read_note(httpd_req_t *r) {
    if(!authorized(r)) return httpd_resp_send_err(r,HTTPD_401_UNAUTHORIZED,"Unauthorized");
    auto *j=cJSON_CreateObject();
    cJSON_AddStringToObject(j,"mac",mac);
    cJSON_AddStringToObject(j,"boot_id",boot_id);
    if(!bsp_display_lock(250)) { cJSON_Delete(j); return unavailable(r,"Busy"); }
    if(request_id[0] && ms()<until && (phase==displayed || phase==gallery)) {
        cJSON_AddStringToObject(j,"request_id",request_id);
        cJSON_AddStringToObject(j,"action",phase==displayed?"save":"view");
        if(phase==displayed) {
            char buf[sketch::wire_size]{};
            mine.encode(buf); cJSON_AddStringToObject(j,"mine",buf);
            answer.encode(buf); cJSON_AddStringToObject(j,"answer",buf);
            cJSON_AddStringToObject(j,"color",reply_color==pink?"pink":reply_color==face::cyan?"mint":"gold");
            cJSON_AddStringToObject(j,"drawing_id",ticket);
            cJSON_AddStringToObject(j,"reply_id",reply_id);
        } else cJSON_AddNumberToObject(j,"index",which);
    } else cJSON_AddStringToObject(j,"action","idle");
    bsp_display_unlock();
    return respond(r,j);
}
static esp_err_t send_note(httpd_req_t *r) {
    if(!authorized(r)) return httpd_resp_send_err(r,HTTPD_401_UNAUTHORIZED,"Unauthorized");
    char raw[2200]{};
    if(r->content_len<2 || r->content_len>=sizeof(raw)) return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Size");
    size_t at=0;
    while(at<r->content_len) {
        int n=httpd_req_recv(r,raw+at,r->content_len-at);
        if(n<=0) return ESP_FAIL;
        at+=n;
    }
    auto *j=cJSON_ParseWithOpts(raw,nullptr,true);
    auto get=[j](const char *k){return cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(j,k));};
    auto num=[j](const char *k){
        auto *p=cJSON_GetObjectItemCaseSensitive(j,k);
        return cJSON_IsNumber(p)&&p->valueint>=0&&p->valueint<=10000000&&p->valuedouble==p->valueint?p->valueint:-1;
    };
    auto id=get("request_id"),a=get("action"),date=get("date"),m=get("mine"),b=get("answer"),c=get("color");
    int count=num("total"),idx=num("index"),no=num("number");
    Drawing first,second;
    bool save=a&&!strcmp(a,"saved")&&no>0;
    bool empty=a&&!strcmp(a,"empty");
    bool page=a&&!strcmp(a,"page")&&idx>=0&&idx<count&&no>0&&date&&strlen(date)==10&&
        strspn(date,"0123456789-")==10&&m&&(!*m||first.decode(m))&&b&&second.decode(b)&&
        c&&(!strcmp(c,"mint")||!strcmp(c,"pink")||!strcmp(c,"gold"));
    if(!id||strlen(id)!=32||!(page||empty||save)) {
        cJSON_Delete(j); return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Invalid note");
    }
    if(!bsp_display_lock(250)) { cJSON_Delete(j); return unavailable(r,"Busy"); }
    bool ok=ms()<until&&!strcmp(request_id,id)&&(save?phase==displayed:phase==gallery);
    if(ok) {
        request_id[0]=0; dirty=true;
        number=empty?0:no;
        if(page) {
            which=idx; total=count;
            mine=first; answer=second;
            reply_color=!strcmp(c,"mint")?face::cyan:!strcmp(c,"gold")?face::gold:pink;
            memcpy(stamp,date,11);
            snprintf(title,sizeof(title),"Touch Notes  #%d",no);
        }
    }
    bsp_display_unlock();
    cJSON_Delete(j);
    if(!ok) return unavailable(r,"Expired");
    httpd_resp_set_type(r,"application/json");
    return httpd_resp_sendstr(r,"{\"ok\":true}");
}
