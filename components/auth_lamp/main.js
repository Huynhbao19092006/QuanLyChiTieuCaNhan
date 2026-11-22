(function () {
    const screen = document.getElementById("lampScreen");
    const cord = document.getElementById("cord");
    const handle = document.getElementById("cordHandle");
    const cordGroup = document.getElementById("cordGroup");
    const cordHit = document.getElementById("cordHit");
    const cordKnob = document.getElementById("cordKnob");
    const lampSvg = document.querySelector(".lamp");

    let lampOn = false;
    let activeDrag = null;
    let lastSentOn = null;
    let springDistance = 0;
    let springVelocity = 0;
    let springTarget = 0;
    let springFrame = null;
    let handleX = 310;
    let handleY = 390;
    let handleVX = 0;
    let handleVY = 0;
    let springTargetX = 310;
    let springTargetY = 390;
    let ambientContext = null;
    let ambientNodes = [];

    function post(type, value) {
        window.parent.postMessage(
            Object.assign(
                { isStreamlitMessage: true, type: type },
                value || {}
            ),
            "*"
        );
    }

    function setReady() {
        post("streamlit:componentReady", { apiVersion: 1 });
    }

    function setHeight(height) {
        post("streamlit:setFrameHeight", { height: height });
    }

    function setLamp(on, allowSound) {
        lampOn = on;
        screen.classList.toggle("is-off", !on);
        screen.classList.toggle("is-on", on);
        if (on) {
            if (allowSound) {
                playClick();
                startAmbient();
            }
            handleY = 420;
            springTargetY = 420;
            handleX = 310;
            springTargetX = 310;
        } else {
            stopAmbient();
            springTarget = 0;
            handleY = 390;
            springTargetY = 390;
            handleX = 310;
            springTargetX = 310;
        }
        setCordPosition(handleX, handleY);
    }

    function startAmbient() {
        stopAmbient();
        try {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            if (!AudioContext) {
                return;
            }
            ambientContext = new AudioContext();
            const master = ambientContext.createGain();
            master.gain.setValueAtTime(.018, ambientContext.currentTime);
            master.connect(ambientContext.destination);

            [261.63, 329.63, 392.0].forEach(function (frequency, index) {
                const oscillator = ambientContext.createOscillator();
                const gain = ambientContext.createGain();
                oscillator.type = "sine";
                oscillator.frequency.value = frequency / 2;
                gain.gain.value = index === 0 ? .22 : .11;
                oscillator.connect(gain);
                gain.connect(master);
                oscillator.start();
                ambientNodes.push(oscillator);
            });
        } catch (_) {
            stopAmbient();
        }
    }

    function stopAmbient() {
        ambientNodes.forEach(function (node) {
            try {
                node.stop();
            } catch (_) {}
        });
        ambientNodes = [];
        if (ambientContext) {
            try {
                ambientContext.close();
            } catch (_) {}
            ambientContext = null;
        }
    }

    function setCordPosition(x, y) {
        const cx = Number(x).toFixed(2);
        const cy = Number(y).toFixed(2);
        handle.setAttribute("cx", cx);
        handle.setAttribute("cy", cy);
        cordHit.setAttribute("cx", cx);
        cordHit.setAttribute("cy", cy);
        cordKnob.setAttribute("cx", cx);
        cordKnob.setAttribute("cy", cy);
        const midX = ((304 + Number(x)) / 2 + (Number(y) - 196) * .08).toFixed(2);
        const midY = ((196 + Number(y)) / 2 - (Number(x) - 304) * .08).toFixed(2);
        cord.setAttribute(
            "d",
            "M304 196 Q" + midX + " " + midY + " " + cx + " " + cy
        );
    }

    function clamp(value, minimum, maximum) {
        return Math.min(maximum, Math.max(minimum, value));
    }

    function sendLampState(on) {
        if (lastSentOn === on) {
            return;
        }
        lastSentOn = on;
        post("streamlit:setComponentValue", {
            value: { lamp_on: on },
        });
    }

    function playClick() {
        try {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            if (!AudioContext) {
                return;
            }
            const context = new AudioContext();
            const oscillator = context.createOscillator();
            const gain = context.createGain();
            oscillator.type = "sine";
            oscillator.frequency.setValueAtTime(132, context.currentTime);
            oscillator.frequency.exponentialRampToValueAtTime(92, context.currentTime + .035);
            gain.gain.setValueAtTime(.025, context.currentTime);
            gain.gain.exponentialRampToValueAtTime(.0001, context.currentTime + .08);
            oscillator.connect(gain);
            gain.connect(context.destination);
            oscillator.start();
            oscillator.stop(context.currentTime + .08);
        } catch (_) {
            // Audio là tùy chọn; animation vẫn hoạt động khi trình duyệt chặn.
        }
    }

    function beginDrag(event) {
        if (event.pointerType === "mouse" && event.button !== 0) {
            return;
        }
        activeDrag = {
            pointerId: event.pointerId,
            startY: event.clientY,
            startX: event.clientX,
            distance: 0,
            lampOnAtStart: lampOn,
        };
        cordGroup.classList.add("is-dragging");
        cordGroup.setPointerCapture(event.pointerId);
        event.preventDefault();
    }

    function renderSpring() {
        const stiffness = .14;
        const damping = .68;
        const forceX = (springTargetX - handleX) * stiffness;
        const forceY = (springTargetY - handleY) * stiffness;
        handleVX = (handleVX + forceX) * damping;
        handleVY = (handleVY + forceY) * damping;
        handleX += handleVX;
        handleY += handleVY;

        setCordPosition(handleX, handleY);

        if (
            Math.abs(handleVX) > .08
            || Math.abs(handleVY) > .08
            || Math.abs(springTargetX - handleX) > .18
            || Math.abs(springTargetY - handleY) > .18
        ) {
            springFrame = window.requestAnimationFrame(renderSpring);
        } else {
            handleX = springTargetX;
            handleY = springTargetY;
            springFrame = null;
        }
    }

    function startSpring(targetX, targetY) {
        springTargetX = targetX;
        springTargetY = targetY;
        handleVX *= .55;
        handleVY *= .55;
        if (!springFrame) {
            springFrame = window.requestAnimationFrame(renderSpring);
        }
    }

    function moveDrag(event) {
        if (!activeDrag || event.pointerId !== activeDrag.pointerId) {
            return;
        }
        const point = lampSvg.createSVGPoint();
        point.x = event.clientX;
        point.y = event.clientY;
        const svgPoint = point.matrixTransform(
            lampSvg.getScreenCTM().inverse()
        );
        const dx = svgPoint.x - 304;
        const dy = svgPoint.y - 196;
        const rawRadius = Math.sqrt(dx * dx + dy * dy);
        const radius = clamp(rawRadius, 95, 290);
        const safeDx = rawRadius > 0 ? dx / rawRadius : 0;
        const safeDy = rawRadius > 0 ? dy / rawRadius : 1;
        const targetX = 304 + safeDx * radius;
        const targetY = 196 + safeDy * radius;

        activeDrag.distance = event.clientY - activeDrag.startY;
        activeDrag.angleDistance = Math.atan2(dy, dx);
        startSpring(targetX, targetY);
    }

    function endDrag(event) {
        if (!activeDrag || event.pointerId !== activeDrag.pointerId) {
            return;
        }
        if (cordGroup.hasPointerCapture(event.pointerId)) {
            cordGroup.releasePointerCapture(event.pointerId);
        }

        const distance = activeDrag.distance;
        const lampOnAtStart = activeDrag.lampOnAtStart;
        activeDrag = null;

        if (!lampOnAtStart && distance >= 70) {
            setLamp(true, true);
            sendLampState(true);
            startSpring(310, 420);
        } else if (lampOn && distance >= 70) {
            setLamp(false, true);
            lastSentOn = false;
            post("streamlit:setComponentValue", {
                value: { lamp_on: false },
            });
            startSpring(310, 390);
        } else {
            setLamp(lampOnAtStart);
            startSpring(310, lampOnAtStart ? 420 : 390);
        }
        window.setTimeout(function () {
            cordGroup.classList.remove("is-dragging");
        }, distance >= 70 ? 80 : 360);
    }

    cordHit.addEventListener("pointerdown", beginDrag);
    handle.addEventListener("pointerdown", beginDrag);
    lampSvg.addEventListener("pointerdown", beginDrag);
    lampSvg.addEventListener("pointermove", moveDrag);
    lampSvg.addEventListener("pointerup", endDrag);
    lampSvg.addEventListener("pointercancel", endDrag);
    cordGroup.addEventListener("pointermove", moveDrag);
    cordGroup.addEventListener("pointerup", endDrag);
    cordGroup.addEventListener("pointercancel", endDrag);

    window.addEventListener("message", function (event) {
        const data = event && event.data;
        if (!data || data.type !== "streamlit:render") {
            return;
        }
        const args = data.args || {};
        lampOn = args.lamp_on === true;
        setLamp(lampOn);
        lastSentOn = lampOn;
    });

    setReady();
    setHeight(window.innerHeight);
    window.addEventListener("resize", function () {
        setHeight(window.innerHeight);
    });
})();
