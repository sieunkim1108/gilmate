(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var ui = {
    modeLabel: $('mode-label'), modeNotice: $('mode-notice'), modeMessage: $('mode-message'), configRetry: $('config-retry'),
    form: $('walk-form'), input: $('place-input'), clear: $('clear-place'), picker: $('place-picker'), options: $('place-options'),
    placeHelp: $('place-help'), placeStatus: $('place-status'), placeRetry: $('place-retry'), demoSearch: $('demo-search'),
    selectedPlace: $('selected-place'), selectedPlaceLabel: $('selected-place-label'), selectedPlaceSource: $('selected-place-source'),
    locationAction: $('location-action'), locationButton: $('location-button'), locationButtonText: $('location-button-text'), find: $('find-button'), submitHelp: $('submit-help'),
    results: $('results-panel'), resultsTitle: $('results-title'), conditions: $('conditions-summary'), edit: $('edit-conditions'),
    announcement: $('results-announcement'), resultState: $('result-state'), stateTitle: $('state-title'), stateMessage: $('state-message'),
    stateAction: $('state-action'), cancel: $('cancel-request'), selection: $('selection'), partial: $('partial-notice'),
    partialMessage: $('partial-message'), partialRetry: $('partial-retry'), listTab: $('list-tab'), detailTab: $('detail-tab'),
    grid: $('result-grid'), list: $('route-list'), listSubtitle: $('list-subtitle'), showDetail: $('show-detail'),
    detailBadge: $('detail-badge'), detailTitle: $('detail-title'), detailMetrics: $('detail-metrics'), detailDiff: $('detail-time-diff'),
    canvas: $('route-canvas'), diagramWrap: $('diagram-wrap'), diagramError: $('diagram-error'), resetDiagram: $('reset-diagram'),
    retryDiagram: $('retry-diagram'), diagramCaption: $('diagram-caption'), offsets: $('offset-info'), evidence: $('evidence-list'),
    description: $('route-description'), source: $('route-source'), safety: $('route-safety'), backList: $('back-to-list')
  };
  var state = {
    config: null, configPending: false, configSeq: 0, mode: null, selected: null, places: [], activePlace: -1,
    searchSeq: 0, searchTimer: null, searchController: null, searchLoading: false, geoSeq: 0, geoLoading: false,
    recSeq: 0, recController: null, recLoading: false, request: null, recommendation: null, selectedRouteId: null,
    view: 'list', action: null, actionKind: '', searchRetry: false, cooldown: { search: 0, recommendation: 0 }, resizeTimer: null
  };
  var demoTerms = ['데모', '가상', '광장', '정원', 'demo'];
  var preferences = { balanced: '상관없어요', park: '공원 주변', low_incline: '완만한 길' };

  function text(node, value) { node.textContent = value == null ? '' : String(value); }
  function empty(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function create(tag, className, value) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (value != null) text(node, value);
    return node;
  }
  function radio(name) {
    var node = ui.form.querySelector('input[name="' + name + '"]:checked');
    return node ? node.value : '';
  }
  function modeAllowed() { return !!state.config && (state.mode === 'synthetic' || (state.mode === 'live' && state.config.live_ready)); }
  function remaining(kind) { return Math.max(0, Math.ceil((state.cooldown[kind] - Date.now()) / 1000)); }
  function newController() { return typeof AbortController !== 'undefined' ? new AbortController() : null; }
  function abort(controller) { if (controller) controller.abort(); }
  function validNumber(x) { return typeof x === 'number' && isFinite(x); }
  function within(x, min, max) { return validNumber(x) && x >= min && x <= max; }
  function nonempty(x) { return typeof x === 'string' && x.trim().length > 0; }
  function object(x) { return x && typeof x === 'object' && !Array.isArray(x); }
  function coord(c) { return object(c) && within(c.lat, -90, 90) && within(c.lng, -180, 180); }
  function point(p) { return Array.isArray(p) && p.length === 2 && within(p[0], -180, 180) && within(p[1], -90, 90); }
  function unique(values) { return values.every(function (v, i) { return values.indexOf(v) === i; }); }
  function integrity(result, why) {
    if (!result) { var err = new Error('Invalid API response: ' + why); err.status = 502; throw err; }
  }
  function sameMode(payload) {
    integrity(object(payload) && payload.data_mode === state.mode && nonempty(payload.request_id), 'data mode/request id');
  }
  function isDemoQuery(q) { return demoTerms.indexOf(q.toLowerCase()) !== -1; }

  function requestJSON(path, body, controller) {
    var options = { method: body === null ? 'GET' : 'POST', cache: 'no-store', credentials: 'same-origin', headers: { Accept: 'application/json' } };
    if (body !== null) { options.headers['Content-Type'] = 'application/json'; options.body = JSON.stringify(body); }
    if (controller) options.signal = controller.signal;
    return fetch(path, options).then(function (response) {
      if (!response.ok) {
        var error = new Error('API error');
        error.status = response.status;
        var retryHeader = response.headers.get('Retry-After');
        if (retryHeader && /^\d+$/.test(retryHeader)) {
          var retry = Number(retryHeader);
          if (validNumber(retry) && retry >= 1 && retry <= 2147483647) error.retryAfter = retry;
        }
        throw error;
      }
      return response.json().catch(function () { var invalid = new Error('Invalid JSON'); invalid.status = 502; throw invalid; });
    });
  }

  function errorMessage(err, kind) {
    var status = err && err.status;
    if (status === 429) {
      if (err.retryAfter) state.cooldown[kind] = Date.now() + err.retryAfter * 1000;
      return err.retryAfter ? '요청이 잠시 제한됐어요. 약 ' + err.retryAfter + '초 후 다시 시도해 주세요.' : '요청이 잠시 제한됐어요. 잠시 후 다시 시도해 주세요.';
    }
    if (status === 400 || status === 422) return '입력한 조건을 확인해 주세요.';
    if (status === 502) return kind === 'search' ? '장소 데이터를 확인하지 못했어요. 다시 시도해 주세요.' : '경로 데이터를 확인하지 못했어요. 잠시 후 다시 시도해 주세요.';
    if (status === 503) return kind === 'search' ? '지금은 장소를 찾기 어려워요. 잠시 후 다시 시도해 주세요.' : '지금은 코스를 찾기 어려워요. 잠시 후 다시 시도해 주세요.';
    if (status === 504) return kind === 'search' ? '장소를 찾는 데 시간이 오래 걸렸어요. 다시 시도해 주세요.' : '코스를 찾는 데 시간이 오래 걸렸어요. 잠시 후 다시 시도해 주세요.';
    return '연결이 원활하지 않아요. 입력한 조건은 그대로예요.';
  }

  function syncControls() {
    var ready = modeAllowed();
    ui.input.disabled = !ready;
    ui.clear.hidden = !ui.input.value;
    ui.demoSearch.disabled = !ready || state.searchLoading || remaining('search') > 0;
    ui.locationButton.disabled = !ready || state.geoLoading;
    text(ui.locationButtonText, state.geoLoading ? '현재 위치 확인 중…' : '내 위치로 찾기');
    var recWait = remaining('recommendation');
    ui.find.disabled = !ready || !state.selected || state.recLoading || recWait > 0;
    ui.find.firstElementChild.textContent = state.recLoading ? '코스를 찾고 있어요' : recWait ? recWait + '초 후 다시 찾기' : '산책 코스 찾기';
    text(ui.submitHelp, !ready ? '서비스 연결을 확인해 주세요.' : !state.selected ? '검색 결과에서 출발 장소를 선택해 주세요.' : recWait ? '요청 제한이 끝나면 다시 시도할 수 있어요.' : state.recLoading ? '조건을 바꾸거나 요청을 취소할 수 있어요.' : '선택한 조건으로 전체 산책 코스를 찾아요.');
    ui.placeRetry.hidden = !state.searchRetry;
    ui.placeRetry.disabled = !ready || state.searchLoading || remaining('search') > 0;
    text(ui.placeRetry, remaining('search') ? remaining('search') + '초 후 다시 검색' : '다시 검색');
    ui.stateAction.disabled = state.actionKind === 'retry' && (state.recLoading || recWait > 0 || !ready || !state.selected);
    if (state.actionKind === 'retry') text(ui.stateAction, recWait ? recWait + '초 후 다시 코스 찾기' : '다시 코스 찾기');
    ui.partialRetry.disabled = recWait > 0 || state.recLoading || !state.selected;
  }

  function loadConfig() {
    if (state.configPending) return;
    var seq = ++state.configSeq;
    state.configPending = true; state.config = null; state.mode = null;
    ui.configRetry.hidden = true; ui.modeLabel.className = 'mode-label'; ui.modeNotice.className = 'notice mode-notice';
    text(ui.modeLabel, '연결 확인 중'); text(ui.modeMessage, '서비스 연결을 확인하고 있어요.');
    ui.demoSearch.hidden = true; ui.locationAction.hidden = true;
    syncControls();
    requestJSON('/api/v1/config', null, null).then(function (data) {
      if (seq !== state.configSeq) return;
      integrity(object(data) && (data.data_mode === 'synthetic' || data.data_mode === 'live') && typeof data.live_ready === 'boolean', 'config');
      state.config = data; state.mode = data.data_mode;
      if (state.mode === 'synthetic') {
        ui.modeLabel.className = 'mode-label is-demo'; text(ui.modeLabel, 'DEMO · 모의 데이터');
        ui.modeNotice.className = 'notice mode-notice is-demo';
        text(ui.modeMessage, '장소와 코스 정보는 모두 모의 데이터예요. 실제 산책에 이용할 수 없어요.');
        ui.input.placeholder = '데모, 광장 또는 정원 검색';
        text(ui.placeHelp, '실제 주소 대신 “데모”를 검색해 보세요. 이 모드에서는 현재 위치를 요청하지 않아요.');
        ui.demoSearch.hidden = false;
      } else {
        ui.modeLabel.className = 'mode-label is-live'; text(ui.modeLabel, '라이브 · 지도 미연동');
        ui.input.placeholder = '장소 이름이나 주소 검색';
        if (data.live_ready) {
          text(ui.modeMessage, '실제 공급자 데이터 요청 모드예요. 지도 타일과 실제 현장 상태는 아직 검증되지 않았어요.');
          text(ui.placeHelp, '검색 결과에서 출발 장소를 선택하세요. 검색어는 장소 조회를 위해 서버·공급자에 전달될 수 있어요.');
          ui.locationAction.hidden = false;
        } else {
          ui.modeNotice.className = 'notice mode-notice is-error';
          text(ui.modeMessage, '경로 공급자가 아직 설정되지 않아 실제 장소·코스를 찾을 수 없어요.');
          text(ui.placeHelp, '공급자 설정 후 이용할 수 있어요.');
          ui.configRetry.hidden = false;
        }
      }
    }).catch(function () {
      if (seq !== state.configSeq) return;
      state.config = null; state.mode = null;
      text(ui.modeLabel, '연결 실패'); ui.modeNotice.className = 'notice mode-notice is-error';
      text(ui.modeMessage, '서비스에 연결하지 못했어요. 서버 연결을 확인한 후 다시 연결해 주세요.');
      ui.configRetry.hidden = false;
    }).then(function () {
      if (seq !== state.configSeq) return;
      state.configPending = false; syncControls();
    });
  }

  function setPlaceStatus(message, error, retry) {
    text(ui.placeStatus, message); ui.placeStatus.className = error ? 'field-status is-error' : 'field-status';
    state.searchRetry = !!retry; syncControls();
  }
  function closePicker() {
    ui.picker.hidden = true; ui.input.setAttribute('aria-expanded', 'false'); ui.input.removeAttribute('aria-activedescendant'); state.activePlace = -1;
  }
  function resetOptions() { closePicker(); state.places = []; empty(ui.options); }
  function openPicker() {
    if (!state.places.length) return;
    ui.picker.hidden = false; ui.input.setAttribute('aria-expanded', 'true');
  }
  function moveOption(index) {
    if (!state.places.length) return;
    openPicker();
    state.activePlace = Math.max(0, Math.min(state.places.length - 1, index));
    for (var i = 0; i < ui.options.children.length; i++) ui.options.children[i].setAttribute('aria-selected', i === state.activePlace ? 'true' : 'false');
    var active = ui.options.children[state.activePlace];
    if (active) { ui.input.setAttribute('aria-activedescendant', active.id); active.scrollIntoView({ block: 'nearest', behavior: 'auto' }); }
  }
  function cancelSearch() {
    state.searchSeq++; clearTimeout(state.searchTimer); state.searchTimer = null; abort(state.searchController); state.searchController = null; state.searchLoading = false;
  }
  function cancelGeo() { state.geoSeq++; state.geoLoading = false; }

  function clearSelected() {
    state.selected = null; ui.selectedPlace.hidden = true; text(ui.selectedPlaceLabel, ''); text(ui.selectedPlaceSource, '');
  }
  function renderIdle(message) {
    renderState('idle', '어떤 산책이 기다릴까요?', message || '출발할 장소를 선택한 다음, 산책 코스를 찾아보세요.', '', null, '');
    text(ui.conditions, '조건을 정하면 코스를 비교할 수 있어요.'); ui.edit.hidden = true;
  }
  function invalidateRecommendation(message) {
    state.recSeq++; abort(state.recController); state.recController = null; state.recLoading = false;
    state.request = null; state.recommendation = null; state.selectedRouteId = null; empty(ui.list); state.view = 'list';
    renderIdle(message); syncControls();
  }
  function resetForPlaceChange() {
    cancelSearch(); cancelGeo(); clearSelected(); resetOptions(); invalidateRecommendation(); setPlaceStatus('', false, false);
  }
  function setPlace(place) {
    cancelSearch(); cancelGeo(); resetOptions(); invalidateRecommendation();
    state.selected = { id: place.id, label: place.label, coordinate: {lat: place.coordinate.lat, lng: place.coordinate.lng}, provider: place.provider };
    ui.input.value = place.label; ui.selectedPlace.hidden = false; text(ui.selectedPlaceLabel, place.label);
    text(ui.selectedPlaceSource, state.mode === 'synthetic' ? '모의 출발 위치 · ' + place.provider : '출발 위치 · ' + place.provider);
    setPlaceStatus('출발할 장소를 선택했어요.', false, false); syncControls();
  }
  function renderPlaces(places) {
    resetOptions(); state.places = places;
    places.forEach(function (place, i) {
      var item = create('li', '', null); item.id = 'place-option-' + i; item.setAttribute('role','option'); item.setAttribute('aria-selected','false');
      item.appendChild(create('span','',place.label)); item.appendChild(create('small','',state.mode === 'synthetic' ? '모의 데이터 · ' + place.provider : place.provider));
      item.addEventListener('pointerdown', function (event) { event.preventDefault(); });
      item.addEventListener('mousedown', function (event) { event.preventDefault(); });
      item.addEventListener('click', function () { setPlace(place); ui.input.focus(); }); ui.options.appendChild(item);
    });
    if (places.length && document.activeElement === ui.input) openPicker();
  }
  function validatePlaces(payload) {
    sameMode(payload);
    integrity(Array.isArray(payload.places) && payload.places.length <= 10, 'places');
    integrity(payload.places.every(function(p){return object(p) && nonempty(p.id) && nonempty(p.label) && nonempty(p.provider) && coord(p.coordinate);}), 'place');
    integrity(unique(payload.places.map(function(p){return p.id;})), 'duplicate place');
  }
  function searchNow() {
    if (!modeAllowed() || state.selected) return;
    cancelSearch(); resetOptions();
    var q = ui.input.value.trim();
    if (!q) { setPlaceStatus('', false, false); return; }
    if (state.mode === 'synthetic' && !isDemoQuery(q)) {
      setPlaceStatus('데모 장소를 찾으려면 “데모”, “광장” 또는 “정원”을 입력해 주세요. 실제 주소를 전송하지 않아요.', false, false); return;
    }
    if (remaining('search')) { setPlaceStatus('요청이 잠시 제한됐어요. 대기 후 다시 검색해 주세요.', true, true); return; }
    if (q.length > 100) { setPlaceStatus('검색어는 100자 이하로 입력해 주세요.', true, false); return; }
    var seq = state.searchSeq;
    state.searchLoading = true; state.searchController = newController(); setPlaceStatus('장소를 찾고 있어요.', false, false);
    requestJSON('/api/v1/places/search', { q: q }, state.searchController).then(function (data) {
      if (seq !== state.searchSeq) return;
      validatePlaces(data); state.searchLoading = false;
      renderPlaces(data.places);
      setPlaceStatus(data.places.length ? '장소 ' + data.places.length + '개를 찾았어요. 출발할 곳을 선택해 주세요.' : '일치하는 장소를 찾지 못했어요. 다른 이름이나 주소로 찾아보세요.', false, false);
    }).catch(function (err) {
      if (seq !== state.searchSeq || (err && err.name === 'AbortError')) return;
      state.searchLoading = false; resetOptions(); setPlaceStatus(errorMessage(err, 'search'), true, true);
    }).then(function () {
      if (seq === state.searchSeq) { state.searchController = null; state.searchLoading = false; syncControls(); }
    });
  }
  function scheduleSearch() {
    resetForPlaceChange();
    if (ui.input.value.trim()) state.searchTimer = setTimeout(searchNow, 320);
    syncControls();
  }
  function useGeolocation() {
    if (!modeAllowed() || state.mode !== 'live' || state.geoLoading) return;
    resetForPlaceChange();
    if (!navigator.geolocation || !window.isSecureContext) { setPlaceStatus('현재 위치를 확인할 수 없는 환경이에요. 출발할 장소를 검색해 주세요.', true, false); return; }
    var seq = ++state.geoSeq; state.geoLoading = true; setPlaceStatus('현재 위치를 확인하고 있어요.', false, false);
    navigator.geolocation.getCurrentPosition(function (position) {
      if (seq !== state.geoSeq || state.mode !== 'live') return;
      var c = {lat:position.coords.latitude,lng:position.coords.longitude};
      state.geoLoading = false;
      if (!coord(c)) { setPlaceStatus('현재 위치를 확인하지 못했어요. 출발할 장소를 검색해 주세요.', true, false); return; }
      setPlace({id:'current-location',label:'현재 위치',coordinate:c,provider:'기기에서 확인한 좌표'});
    }, function (err) {
      if (seq !== state.geoSeq) return;
      state.geoLoading = false; setPlaceStatus(err && err.code === 1 ? '위치를 알려주지 않아도 괜찮아요. 출발할 장소를 검색해 주세요.' : '현재 위치를 확인하지 못했어요. 출발할 장소를 검색하거나 다시 시도해 주세요.', false, false);
    }, { enableHighAccuracy:false, timeout:8000, maximumAge:0 });
  }

  function validateRoute(route, target) {
    integrity(object(route) && nonempty(route.id) && nonempty(route.title) && route.mode === 'walking' && nonempty(route.provider), 'route base');
    integrity(validNumber(route.distance_meters) && route.distance_meters > 0 && within(route.duration_seconds,target * 60 * 0.8,target * 60 * 1.2), 'route metrics');
    integrity(route.route_type === 'loop' || route.route_type === 'out_and_back', 'route type');
    integrity(within(route.start_offset_meters,0,100) && within(route.end_offset_meters,0,100) && within(route.return_gap_meters,0,20), 'offsets');
    var geometry = route.geometry;
    integrity(object(geometry) && geometry.type === 'LineString' && Array.isArray(geometry.coordinates) && geometry.coordinates.length >= 2 && geometry.coordinates.every(point), 'geometry');
    integrity(geometry.coordinates.some(function(p){return p[0] !== geometry.coordinates[0][0] || p[1] !== geometry.coordinates[0][1];}), 'zero-span geometry');
    integrity(Array.isArray(route.evidence) && route.evidence.length === 2, 'evidence count');
    integrity(route.evidence.every(function(e){return object(e) && (e.kind === 'park' || e.kind === 'low_incline') && ['verified','not_present','unknown'].indexOf(e.status) !== -1 && (e.status === 'unknown' || (nonempty(e.source) && nonempty(e.detail)));}), 'evidence');
    integrity(unique(route.evidence.map(function(e){return e.kind;})), 'duplicate evidence');
    integrity(route.description_source === 'template' && nonempty(route.description), 'description');
  }
  function validateRecommendations(payload, target) {
    sameMode(payload);
    integrity((payload.status === 'ok' || payload.status === 'no_results') && Array.isArray(payload.routes) && payload.routes.length <= 3 && typeof payload.partial === 'boolean' && Array.isArray(payload.warnings), 'recommendation');
    integrity(unique(payload.warnings) && payload.warnings.every(function(w){return w === 'some_candidates_unavailable';}), 'warnings');
    if (payload.status === 'ok') {
      integrity(payload.routes.length >= 1 && payload.reason === undefined, 'empty ok');
      integrity(payload.partial ? payload.warnings.length > 0 : payload.warnings.length === 0, 'partial flags');
      payload.routes.forEach(function(r){validateRoute(r,target);});
      integrity(unique(payload.routes.map(function(r){return r.id;})), 'duplicate routes');
    } else {
      integrity(payload.routes.length === 0 && !payload.partial && payload.warnings.length === 0 && ['no_eligible_routes','unsupported_area'].indexOf(payload.reason) !== -1, 'no results');
    }
  }
  function renderState(kind, title, message, actionLabel, action, actionKind) {
    ui.resultState.hidden = false; ui.resultState.setAttribute('data-state',kind); ui.selection.hidden = true;
    text(ui.stateTitle,title); text(ui.stateMessage,message); if (kind !== 'idle') text(ui.announcement,title + ' ' + message);
    state.action = action || null; state.actionKind = actionKind || '';
    ui.stateAction.hidden = !action; if (action) text(ui.stateAction,actionLabel);
    ui.cancel.hidden = kind !== 'loading'; syncControls();
  }
  function focusResults() {
    ui.resultsTitle.focus({preventScroll:true});
    ui.results.scrollIntoView({block:'start',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
  }
  function editConditions() {
    invalidateRecommendation('조건을 정한 다음 다시 코스를 찾아보세요.');
    ui.input.focus({preventScroll:true}); ui.form.scrollIntoView({block:'start',behavior:'auto'});
  }
  function summarize(req) { return req.label + ' · 목표 ' + req.duration_minutes + '분 · ' + preferences[req.preference]; }
  function cancelRecommendation() {
    invalidateRecommendation('코스 찾기를 취소했어요. 조건을 바꾸거나 다시 찾을 수 있어요.');
    text(ui.announcement, '코스 찾기를 취소했어요.'); ui.find.focus();
  }
  function findRoutes() {
    if (!modeAllowed() || !state.selected || state.recLoading || remaining('recommendation')) return;
    var duration = Number(radio('duration')); var preference = radio('preference');
    if ([20,30,45,60].indexOf(duration) === -1 || !preferences[preference]) {text(ui.submitHelp,'목표 시간과 선호를 확인해 주세요.');return;}
    cancelSearch(); cancelGeo(); closePicker();
    var seq = ++state.recSeq; abort(state.recController); state.recController = newController();
    state.recLoading = true; state.recommendation = null; state.selectedRouteId = null; empty(ui.list);
    var req = {start:{lat:state.selected.coordinate.lat,lng:state.selected.coordinate.lng},duration_minutes:duration,preference:preference,label:state.selected.label};
    state.request = req; text(ui.conditions,summarize(req)); ui.edit.hidden = false;
    renderState('loading','산책 코스를 찾고 있어요','잠시만 기다려 주세요. 조건을 바꾸거나 요청을 취소할 수 있어요.','',null,''); focusResults();
    requestJSON('/api/v1/recommendations',{start:req.start,duration_minutes:req.duration_minutes,preference:req.preference},state.recController).then(function(payload){
      if (seq !== state.recSeq) return;
      validateRecommendations(payload,req.duration_minutes); state.recLoading = false;
      if (payload.status === 'no_results') {
        state.recommendation = null; state.selectedRouteId = null;
        ui.edit.hidden = true;
        renderState('empty', payload.reason === 'unsupported_area' ? '아직 지원하지 않는 지역이에요' : '조건에 맞는 코스가 없어요', payload.reason === 'unsupported_area' ? '다른 출발지를 선택해 주세요.' : '시간을 조정하거나 출발지를 바꿔보세요.', '조건 바꾸기',editConditions,'edit');
      } else {
        state.recommendation = payload; state.selectedRouteId = payload.routes[0].id;
        showResults();
      }
    }).catch(function(err){
      if (seq !== state.recSeq || (err && err.name === 'AbortError')) return;
      state.recLoading = false; state.recommendation = null; state.selectedRouteId = null;
      renderState('error','코스를 불러오지 못했어요',errorMessage(err,'recommendation'),'다시 코스 찾기',findRoutes,'retry');
    }).then(function(){
      if (seq === state.recSeq) {state.recLoading = false; state.recController = null; syncControls();}
    });
  }

  function routeType(route) { return route.route_type === 'loop' ? '순환 코스' : '왕복 코스'; }
  function minutes(route) { return Math.ceil(route.duration_seconds / 60); }
  function distance(route) { return route.distance_meters >= 1000 ? (route.distance_meters / 1000).toFixed(1) + ' km' : Math.max(1,Math.round(route.distance_meters)) + ' m'; }
  function metrics(route) { return '예상 ' + minutes(route) + '분 · ' + distance(route); }
  function timeDifference(route) {var d=minutes(route)-state.request.duration_minutes; return d>0 ? '목표보다 약 ' + d + '분 길어요.' : '';}
  function getEvidence(route, kind) { return route.evidence.filter(function(e){return e.kind === kind;})[0]; }
  function evidenceLabel(item) {
    var name = item.kind === 'park' ? '공원 주변' : '완만한 길';
    if (item.status === 'verified') return name + ' 확인됨';
    if (item.status === 'not_present') return name + ' 조건 불일치';
    return name + ' 자료 부족';
  }
  function getRoute() {
    if (!state.recommendation) return null;
    return state.recommendation.routes.filter(function(r){return r.id === state.selectedRouteId;})[0] || null;
  }
  function renderRouteList(focusId) {
    empty(ui.list);
    state.recommendation.routes.forEach(function(route){
      var selected = route.id === state.selectedRouteId;
      var button = create('button','route-card'); button.type = 'button'; button.setAttribute('aria-pressed',selected?'true':'false');
      var top = create('span','card-top'); top.appendChild(create('strong','card-title',route.title));
      if(selected) top.appendChild(create('span','selected-indicator','선택됨'));
      button.appendChild(top); button.appendChild(create('span','card-metrics',metrics(route)));
      button.appendChild(create('span','card-meta',(state.mode === 'synthetic' ? '모의 코스 · ' : '') + routeType(route)));
      var diff = timeDifference(route); if (diff) button.appendChild(create('span','card-target',diff));
      if (state.request.preference !== 'balanced') {
        var item = getEvidence(route,state.request.preference); button.appendChild(create('span','card-evidence ' + item.status,evidenceLabel(item)));
      }
      button.addEventListener('click',function(){state.selectedRouteId=route.id;renderRouteList(route.id);renderDetails();text(ui.announcement,route.title+' 선택됨');});
      ui.list.appendChild(button); if (focusId === route.id) button.focus({preventScroll:true});
    });
  }
  function offsetText(value) {return value === 0 ? '0 m' : (value < 1 ? '1 m 미만' : '약 ' + Math.round(value) + ' m');}
  function renderDetails() {
    var routes = state.recommendation.routes;
    text($('route-position'), (routes.indexOf(getRoute()) + 1) + ' / ' + routes.length);
    var route = getRoute(); if (!route) return;
    var demo = state.mode === 'synthetic';
    text(ui.detailBadge,(demo?'모의 코스 · ':'')+routeType(route)); text(ui.detailTitle,route.title); text(ui.detailMetrics,metrics(route)); text(ui.detailDiff,timeDifference(route));
    text(ui.diagramCaption,demo ? '모의 좌표로 그린 경로 도식이에요. 실제 지도·지형·도로·길안내를 제공하지 않아요.' : '제공된 경로 좌표만 도식화했어요. 실제 지도 타일·지형·도로 및 실시간 길안내는 제공하지 않아요.');
    ui.canvas.setAttribute('aria-label',(demo?'모의 ':'')+route.title+' 경로 도식. '+metrics(route)+'. 선택 출발 위치, 경로 시작점 및 복귀 지점은 범례와 아래 정보에서 확인할 수 있습니다.');
    empty(ui.offsets);
    ui.offsets.appendChild(create('p','', '출발 위치 ↔ 경로 시작점 직선거리 ' + offsetText(route.start_offset_meters)));
    ui.offsets.appendChild(create('p','', '출발 위치 ↔ 복귀 지점 직선거리 ' + offsetText(route.end_offset_meters)));
    ui.offsets.appendChild(create('p','', '시작점 ↔ 복귀 지점 직선거리 ' + offsetText(route.return_gap_meters)));
    empty(ui.evidence);
    route.evidence.forEach(function(item){
      var el=create('div','evidence-item '+item.status); el.appendChild(create('strong','',(demo?'모의 근거 · ':'')+evidenceLabel(item)));
      if(item.status === 'unknown') el.appendChild(create('p','','자료가 부족해 실제 특성을 판단할 수 없어요.'));
      else {el.appendChild(create('p','',item.detail));el.appendChild(create('small','','정보 출처: '+item.source));}
      ui.evidence.appendChild(el);
    });
    text(ui.description,route.description); text(ui.source,(demo?'모의 경로 데이터 출처: ':'경로 데이터: ')+route.provider);
    text(ui.safety,demo?'거리, 시간, 특징은 모두 테스트 응답입니다. 실제 산책이나 길안내에 이용할 수 없어요.':'표시된 길과 예상 시간은 제공된 데이터에 기반해요. 실제 통행 가능 여부와 안전은 보장하지 않아요.');
    ui.canvas.hidden=false; ui.diagramError.hidden=true; drawDiagram();
  }
  function switchView(view, moveFocus) {
    state.view = view; ui.grid.setAttribute('data-view',view); ui.listTab.setAttribute('aria-pressed',view==='list'?'true':'false');ui.detailTab.setAttribute('aria-pressed',view==='detail'?'true':'false');
    if(view==='detail') {requestAnimationFrame(drawDiagram);if(moveFocus) {ui.detailTab.focus();ui.detailTab.scrollIntoView({block:'nearest'});}}
    else if (moveFocus) {
      var card = ui.list.querySelector('[aria-pressed="true"]');
      if (card) {
        card.focus({preventScroll:true});
        card.scrollIntoView({block:'center'});
      }
    }
  }
  function showResults() {
    state.action = null; state.actionKind = ''; ui.resultState.hidden = true; ui.selection.hidden = false; ui.edit.hidden=false;
    var count=state.recommendation.routes.length;
    $('route-switcher').hidden = count < 2;
    text(ui.listSubtitle,count+'개의 '+(state.mode==='synthetic'?'모의 ':'')+'코스를 비교해 보세요.');
    text(ui.announcement,'조건에 가까운 '+(state.mode==='synthetic'?'모의 ':'')+'코스 '+count+'개를 찾았어요.');
    ui.partial.hidden = !state.recommendation.partial; if(state.recommendation.partial)text(ui.partialMessage,'일부 코스만 확인했어요. 지금 확인된 '+count+'개를 보여드려요.');
    renderRouteList(); switchView('list',false); renderDetails(); syncControls();
  }

  function lonDelta(lon,base) { return ((lon - base + 540) % 360) - 180; }
  function drawDiagram() {
    var route=getRoute(); if(!route || !state.request || ui.selection.hidden) return;
    var canvas=ui.canvas,rect=canvas.getBoundingClientRect(); if(rect.width<2 || rect.height<2) return;
    try {
      var ctx=canvas.getContext('2d'); if(!ctx) throw new Error('canvas unavailable');
      var width=rect.width,height=rect.height,dpr=Math.min(window.devicePixelRatio||1,2);
      canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,width,height);
      var coords=route.geometry.coordinates; var base=coords[0]; var lat=coords.reduce(function(sum,p){return sum+p[1];},0)/coords.length;
      var cos=Math.max(0.01,Math.abs(Math.cos(lat*Math.PI/180)));
      function local(p){return [lonDelta(p[0],base[0])*cos,p[1]-base[1]];}
      var path=coords.map(local),req=local([state.request.start.lng,state.request.start.lat]),all=path.concat([req]);
      var minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;
      all.forEach(function(p){minX=Math.min(minX,p[0]);maxX=Math.max(maxX,p[0]);minY=Math.min(minY,p[1]);maxY=Math.max(maxY,p[1]);});
      var padding=Math.min(48,Math.max(28,width*.12)); var dx=Math.max(maxX-minX,1e-10),dy=Math.max(maxY-minY,1e-10),scale=Math.min((width-2*padding)/dx,(height-2*padding)/dy);
      integrity(validNumber(scale) && scale>0,'diagram scale');
      function project(p){return [width/2+(p[0]-(minX+maxX)/2)*scale,height/2-(p[1]-(minY+maxY)/2)*scale];}
      var screen=path.map(project),origin=project(req),start=screen[0],end=screen[screen.length-1];
      ctx.strokeStyle='#dce6dd';ctx.lineWidth=1;ctx.setLineDash([]);
      for(var x=18;x<width;x+=30){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,height);ctx.stroke();}
      for(var y=18;y<height;y+=30){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(width,y);ctx.stroke();}
      ctx.beginPath();screen.forEach(function(p,i){if(i===0)ctx.moveTo(p[0],p[1]);else ctx.lineTo(p[0],p[1]);});ctx.lineJoin='round';ctx.lineCap='round';ctx.strokeStyle='#fff';ctx.lineWidth=8;ctx.stroke();ctx.strokeStyle='#166847';ctx.lineWidth=5;ctx.stroke();
      ctx.beginPath();ctx.arc(origin[0],origin[1],11,0,Math.PI*2);ctx.fillStyle='#fff';ctx.fill();ctx.strokeStyle='#386090';ctx.lineWidth=2.5;ctx.stroke();
      ctx.beginPath();ctx.arc(start[0],start[1],7,0,Math.PI*2);ctx.fillStyle='#166847';ctx.fill();
      ctx.strokeStyle='#795d34';ctx.lineWidth=2.5;ctx.strokeRect(end[0]-6,end[1]-6,12,12);
      var markers=[{p:origin,label:'출발'},{p:start,label:'S'},{p:end,label:'E'}],groups=[];
      markers.forEach(function(marker){var group=groups.filter(function(g){return Math.hypot(g.p[0]-marker.p[0],g.p[1]-marker.p[1])<28;})[0];if(group)group.label+=' / '+marker.label;else groups.push({p:marker.p,label:marker.label});});
      ctx.font='600 11px system-ui, sans-serif';ctx.textBaseline='middle';ctx.textAlign='left';
      groups.forEach(function(g){var tw=ctx.measureText(g.label).width+11,x=Math.max(3,Math.min(width-tw-3,g.p[0]-tw/2)),y=g.p[1]-23;if(y<10)y=g.p[1]+23;ctx.fillStyle='#fff';ctx.fillRect(x,y-9,tw,18);ctx.fillStyle='#172a24';ctx.fillText(g.label,x+5,y);});
      ui.diagramError.hidden=true;canvas.hidden=false;
    } catch (error) {ui.diagramError.hidden=false; canvas.hidden=true;}
  }
  function stepRoute(delta) {
    var routes = state.recommendation.routes;
    var index = routes.indexOf(getRoute());
    state.selectedRouteId = routes[(index + delta + routes.length) % routes.length].id;
    renderRouteList();
    renderDetails();
    text(ui.announcement, getRoute().title + ' · ' + metrics(getRoute()));
  }
  $('prev-route').addEventListener('click', function(){ stepRoute(-1); });
  $('next-route').addEventListener('click', function(){ stepRoute(1); });

  function retryDiagram(){ui.canvas.hidden=false;requestAnimationFrame(drawDiagram);}

  ui.configRetry.addEventListener('click',loadConfig);
  ui.input.addEventListener('input',scheduleSearch);
  ui.input.addEventListener('keydown',function(event){
    if (event.isComposing || event.keyCode === 229) return;
    if(event.key==='ArrowDown' && state.places.length){event.preventDefault();moveOption(state.activePlace+1);}
    else if(event.key==='ArrowUp' && state.places.length){event.preventDefault();moveOption(state.activePlace<0?state.places.length-1:state.activePlace-1);}
    else if (event.key === 'Escape' && (!ui.picker.hidden || state.searchLoading || state.searchTimer)) {
      event.preventDefault();
      cancelSearch();
      closePicker();
      setPlaceStatus('검색을 닫았어요. Enter로 다시 검색할 수 있어요.', false, false);
      syncControls();
    }
    else if(event.key==='Enter' && !state.selected){event.preventDefault();if(!ui.picker.hidden && state.activePlace>=0 && state.places[state.activePlace])setPlace(state.places[state.activePlace]);else searchNow();}
  });
  ui.input.addEventListener('blur',function(){closePicker();});
  document.addEventListener('click',function(event){if(!ui.picker.contains(event.target) && event.target!==ui.input)closePicker();});
  ui.clear.addEventListener('click',function(){ui.input.value='';resetForPlaceChange();ui.input.focus();syncControls();});
  ui.demoSearch.addEventListener('click',function(){if(state.mode!=='synthetic')return;ui.input.value='데모';resetForPlaceChange();ui.input.focus();searchNow();});
  ui.placeRetry.addEventListener('click',function(){ui.input.focus();searchNow();});ui.locationButton.addEventListener('click',useGeolocation);
  ui.form.addEventListener('change',function(event){if(event.target.name === 'duration' || event.target.name === 'preference')invalidateRecommendation('조건을 바꿨어요. 새 코스를 찾아보세요.');});
  ui.form.addEventListener('submit',function(event){event.preventDefault();findRoutes();});
  ui.edit.addEventListener('click',editConditions); ui.cancel.addEventListener('click',cancelRecommendation);ui.stateAction.addEventListener('click',function(){if(state.action)state.action();});ui.partialRetry.addEventListener('click',findRoutes);
  ui.listTab.addEventListener('click',function(){switchView('list',false);});ui.detailTab.addEventListener('click',function(){switchView('detail',false);});ui.showDetail.addEventListener('click',function(){switchView('detail',true);});ui.backList.addEventListener('click',function(){switchView('list',true);});
  ui.resetDiagram.addEventListener('click',retryDiagram);ui.retryDiagram.addEventListener('click',retryDiagram);
  function onResize(){clearTimeout(state.resizeTimer);state.resizeTimer=setTimeout(drawDiagram,80);}
  window.addEventListener('resize',onResize); if(typeof ResizeObserver!=='undefined'){new ResizeObserver(onResize).observe(ui.diagramWrap);}
  setInterval(function(){if(state.cooldown.search || state.cooldown.recommendation){if(!remaining('search'))state.cooldown.search=0;if(!remaining('recommendation'))state.cooldown.recommendation=0;syncControls();}},1000);
  loadConfig();
}());
