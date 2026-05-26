// ===== Employee Management System - client-side helpers =====

// 1. Confirm destructive actions before navigation.
document.addEventListener('click', function (event) {
    const target = event.target.closest('[data-confirm]');
    if (target) {
        const message = target.getAttribute('data-confirm');
        if (!window.confirm(message)) {
            event.preventDefault();
        }
    }
});

// 2. Live search/filter on the employee list page.
(function () {
    const searchBox = document.getElementById('searchBox');
    const table = document.getElementById('employeeTable');
    const visibleCountEl = document.getElementById('visibleCount');
    const totalCountEl = document.getElementById('totalCount');
    if (!searchBox || !table) return;

    const rows = Array.from(table.querySelectorAll('tbody tr'))
        .filter(r => !r.querySelector('.empty'));

    function applyFilter() {
        const term = searchBox.value.trim().toLowerCase();
        let visible = 0;
        rows.forEach(row => {
            const text = row.innerText.toLowerCase();
            const match = term === '' || text.includes(term);
            row.style.display = match ? '' : 'none';
            if (match) visible++;
        });
        if (visibleCountEl) visibleCountEl.textContent = visible;
    }

    if (totalCountEl) totalCountEl.textContent = rows.length;
    applyFilter();
    searchBox.addEventListener('input', applyFilter);
})();

// 3. Auto-dismiss flash messages after 4 seconds.
window.addEventListener('DOMContentLoaded', function () {
    const flash = document.querySelector('.flash');
    if (!flash) return;
    setTimeout(function () {
        flash.style.transition = 'opacity 0.4s';
        flash.style.opacity = '0';
        setTimeout(() => flash.remove(), 400);
    }, 4000);
});
