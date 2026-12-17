/* 喜甜派对布置 · 管理工作台 — NAS 本地数据适配器（V13）
 * 在页面主脚本之前加载，提供与 WorkBuddy 云端一致的 window.__SMART_PAGE__.database 接口，
 * 底层通过 HTTP 调用本机 NAS 后端（/api/*），数据全部存储在 NAS 本地 SQLite 中。
 */
window.__SMART_PAGE__ = (function () {
  'use strict';
  var API = '/api';
  var ORDERS_DB = '9lxt8l7oZiwhfN3G8ZBFvo';
  var EXPENSES_DB = '119pfhf6ZrGUoZaqRE4GEK';

  function resolveDb(databaseId) {
    return databaseId === ORDERS_DB ? 'orders' : 'expenses';
  }

  var handlers = [];
  var connHandlers = [];
  var lastRev = 0;
  var isOnline = true;

  function notifyConn(online) {
    if (isOnline === online) return;
    isOnline = online;
    for (var i = 0; i < connHandlers.length; i++) {
      try { connHandlers[i](online); } catch (e) {}
    }
  }

  function req(method, url, body) {
    return fetch(url, {
      method: method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      notifyConn(true);
      return r.json();
    }).then(function (d) {
      if (d && typeof d.rev === 'number' && d.rev > lastRev) {
        lastRev = d.rev;
      }
      return d;
    });
  }

  /* 多设备同步：轮询服务端修订号，其他设备写入后自动刷新（本机自写已同步 rev，不重复拉取） */
  function pollRev() {
    fetch(API + '/rev', { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (d) {
      notifyConn(true);
      if (lastRev !== 0 && d.rev !== lastRev) {
        for (var i = 0; i < handlers.length; i++) {
          try { handlers[i]({ databaseIds: [ORDERS_DB, EXPENSES_DB] }); } catch (e) {}
        }
      }
      if (typeof d.rev === 'number') lastRev = d.rev;
    }).catch(function () {
      notifyConn(false);
    });
  }
  pollRev();
  setInterval(pollRev, 5000);

  return {
    __isNas: true,
    database: {
      getSchema: function (p) {
        return req('GET', API + '/schema/' + resolveDb(p.databaseId));
      },
      query: function (p) {
        var sort = (p.sorts && p.sorts[0]) || {};
        var qs = '?sort=' + encodeURIComponent(sort.property || '') +
          '&dir=' + encodeURIComponent(sort.direction || 'descending') +
          '&pageSize=' + encodeURIComponent(p.pageSize || 50) +
          (p.startCursor ? '&startCursor=' + encodeURIComponent(p.startCursor) : '');
        return req('GET', API + '/records/' + resolveDb(p.databaseId) + qs);
      },
      getRecord: function (p) {
        return req('GET', API + '/records/' + resolveDb(p.databaseId) + '/' + encodeURIComponent(p.recordId));
      },
      addRecord: function (p) {
        return req('POST', API + '/records/' + resolveDb(p.databaseId), { properties: p.properties });
      },
      updateRecord: function (p) {
        return req('PATCH', API + '/records/' + resolveDb(p.databaseId) + '/' + encodeURIComponent(p.recordId),
          { properties: p.properties || {} });
      },
      deleteRecord: function (p) {
        return req('DELETE', API + '/records/' + resolveDb(p.databaseId) + '/' + encodeURIComponent(p.recordId));
      },
      uploadImage: function (p) {
        return req('POST', API + '/upload', { data: p.data, contentType: p.contentType, fileName: p.fileName });
      },
      onUpdated: function (handler) {
        handlers.push(handler);
      },
      onConnectionChange: function (handler) {
        connHandlers.push(handler);
      }
    }
  };
})();
