const TicketingApp = {
    loading: false,
    loadingCounter: 0,

    showGlobalLoading: function(message = '加载中...') {
        this.loadingCounter++;
        this.loading = true;
        
        let loadingOverlay = document.getElementById('global-loading');
        if (!loadingOverlay) {
            loadingOverlay = document.createElement('div');
            loadingOverlay.id = 'global-loading';
            loadingOverlay.className = 'global-loading';
            loadingOverlay.innerHTML = `
                <div class="loading-spinner"></div>
                <p class="loading-text">${message}</p>
            `;
            document.body.appendChild(loadingOverlay);
        } else {
            const loadingText = loadingOverlay.querySelector('.loading-text');
            if (loadingText) {
                loadingText.textContent = message;
            }
            loadingOverlay.classList.remove('hidden');
        }
    },

    hideGlobalLoading: function() {
        this.loadingCounter--;
        if (this.loadingCounter <= 0) {
            this.loadingCounter = 0;
            this.loading = false;
            
            const loadingOverlay = document.getElementById('global-loading');
            if (loadingOverlay) {
                loadingOverlay.classList.add('hidden');
            }
        }
    },

    showPageLoading: function() {
        let pageLoading = document.getElementById('page-loading');
        if (!pageLoading) {
            pageLoading = document.createElement('div');
            pageLoading.id = 'page-loading';
            pageLoading.className = 'page-loading';
            document.body.insertBefore(pageLoading, document.body.firstChild);
        } else {
            pageLoading.classList.remove('hidden');
        }
    },

    hidePageLoading: function() {
        const pageLoading = document.getElementById('page-loading');
        if (pageLoading) {
            pageLoading.classList.add('hidden');
        }
    },

    setButtonLoading: function(button, loading = true) {
        if (!button) return;

        if (loading) {
            button.dataset.originalText = button.innerHTML;
            button.classList.add('btn-loading');
            button.innerHTML = '<span>加载中...</span>';
            button.disabled = true;
        } else {
            button.classList.remove('btn-loading');
            if (button.dataset.originalText) {
                button.innerHTML = button.dataset.originalText;
            }
            button.disabled = false;
        }
    },

    submitFormWithLoading: function(form, message = '处理中...') {
        const submitBtn = form.querySelector('button[type="submit"]');
        this.setButtonLoading(submitBtn, true);
        this.showGlobalLoading(message);
    },

    init: function() {
        document.addEventListener('DOMContentLoaded', () => {
            this.hidePageLoading();
            this.hideGlobalLoading();
        });

        document.addEventListener('submit', (e) => {
            const form = e.target;
            if (form.method.toLowerCase() === 'post') {
                this.submitFormWithLoading(form, '提交中...');
            }
        });

        document.querySelectorAll('a[href]:not([href^="#"])').forEach(link => {
            link.addEventListener('click', (e) => {
                const href = link.getAttribute('href');
                if (href && !href.startsWith('javascript:') && !link.hasAttribute('target')) {
                    this.showPageLoading();
                }
            });
        });

        window.addEventListener('beforeunload', () => {
            this.showPageLoading();
        });
    }
};

TicketingApp.init();

if (typeof window.jQuery !== 'undefined') {
    $(document).ajaxStart(function() {
        TicketingApp.showGlobalLoading('请求中...');
    }).ajaxStop(function() {
        TicketingApp.hideGlobalLoading();
    });
}
