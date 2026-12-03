/* 喜甜派对·管理工作台 — NAS 本地数据适配器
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

  function req(method, url, body) {
    return fetch(url, {
      method: method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }

  /* 多设备同步：轮询服务端修订号，任何设备写入后其他设备自动刷新 */
  var handlers = [];
  var lastRev = 0;
  function pollRev() {
    fetch(API + '/rev').then(function (r) { return r.json(); }).then(function (d) {
      if (lastRev !== 0 && d.rev !== lastRev) {
        for (var i = 0; i < handlers.length; i++) {
          try { handlers[i]({ databaseIds: [ORDERS_DB, EXPENSES_DB] }); } catch (e) {}
        }
      }
      lastRev = d.rev;
    }).catch(function () {});
  }
  pollRev();
  setInterval(pollRev, 5000);

  return {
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
      }
    }
  };
})();
