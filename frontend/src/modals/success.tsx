


export function Success({ onClose }: { onClose: () => void }) {
    return (
        <div
        className="login-modal-bg"
        onClick={onClose}   
        >
        <div
            className="login-modal"
            onClick={e => e.stopPropagation()}
        >
            <h2>Success!</h2>
            <p>Your action was successful.</p>
            <button onClick={onClose} className="default-btn">Close</button>
        </div>
        </div>
    );
}