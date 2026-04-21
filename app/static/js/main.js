document.addEventListener('DOMContentLoaded', function() {
    const flashMessages = document.querySelectorAll('.alert');
    flashMessages.forEach(function(alert) {
        setTimeout(function() {
            alert.style.opacity = '0';
            alert.style.transition = 'opacity 0.5s';
            setTimeout(function() {
                alert.remove();
            }, 500);
        }, 5000);
    });

    const seatCheckboxes = document.querySelectorAll('.seat-checkbox');
    seatCheckboxes.forEach(function(checkbox) {
        const seat = checkbox.closest('.seat');
        if (checkbox.checked) {
            seat.classList.add('selected');
        }
        
        seat.addEventListener('click', function(e) {
            if (e.target !== checkbox) {
                if (!checkbox.disabled) {
                    checkbox.checked = !checkbox.checked;
                    seat.classList.toggle('selected');
                    updateSelectedSeats();
                }
            }
        });
        
        checkbox.addEventListener('change', function() {
            seat.classList.toggle('selected');
            updateSelectedSeats();
        });
    });

    function updateSelectedSeats() {
        const selected = document.querySelectorAll('.seat-checkbox:checked');
        const selectedSeats = Array.from(selected).map(cb => cb.value);
        const totalCount = selectedSeats.length;
        
        const selectedSeatsElement = document.getElementById('selectedSeats');
        const totalPriceElement = document.getElementById('totalPrice');
        
        if (selectedSeatsElement) {
            if (selectedSeats.length > 0) {
                selectedSeatsElement.textContent = selectedSeats.join(', ');
            } else {
                selectedSeatsElement.textContent = '未选择';
            }
        }
        
        if (totalPriceElement && window.ticketPrice) {
            totalPriceElement.textContent = (totalCount * window.ticketPrice).toFixed(2);
        }
    }

    const bookButton = document.getElementById('bookButton');
    if (bookButton) {
        bookButton.addEventListener('click', function(e) {
            const selected = document.querySelectorAll('.seat-checkbox:checked');
            if (selected.length === 0) {
                e.preventDefault();
                alert('请至少选择一个座位。');
            }
        });
    }

    const confirmForm = document.getElementById('confirmForm');
    if (confirmForm) {
        confirmForm.addEventListener('submit', function(e) {
            if (!confirm('确认购买所选座位的门票吗？')) {
                e.preventDefault();
            }
        });
    }

    const deleteButtons = document.querySelectorAll('.delete-btn');
    deleteButtons.forEach(function(btn) {
        btn.addEventListener('click', function(e) {
            if (!confirm('确定要删除此项目吗？此操作不可撤销。')) {
                e.preventDefault();
            }
        });
    });

    const forms = document.querySelectorAll('form');
    forms.forEach(function(form) {
        const submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn) {
            form.addEventListener('submit', function() {
                submitBtn.disabled = true;
                submitBtn.textContent = '提交中...';
            });
        }
    });
});
