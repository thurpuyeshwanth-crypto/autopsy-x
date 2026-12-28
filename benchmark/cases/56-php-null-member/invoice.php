<?php
function total(?Invoice $invoice): float {
    return $invoice->total();
}
