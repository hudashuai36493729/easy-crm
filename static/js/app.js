// Easy CRM 全局脚本
document.addEventListener('DOMContentLoaded', function () {
  // 危险操作二次确认：<form data-confirm="提示文字">
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (!window.confirm(f.getAttribute('data-confirm'))) e.preventDefault();
    });
  });

  // flash 提示自动消失（3.5 秒）
  document.querySelectorAll('.alert').forEach(function (a) {
    setTimeout(function () {
      var b = new bootstrap.Alert(a);
      b.close();
    }, 3500);
  });

  // 重置搜索表单并重新提交：<button data-reset-form="#searchForm">
  document.querySelectorAll('[data-reset-form]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var target = document.querySelector(btn.getAttribute('data-reset-form'));
      if (target) { target.reset(); target.submit(); }
    });
  });

  // 顶栏滚动阴影
  var topbar = document.getElementById('topbar');
  if (topbar) {
    var onScroll = function () { topbar.classList.toggle('is-scrolled', window.scrollY > 4); };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }
});
