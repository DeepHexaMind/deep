/*
 ** Author: Santosh Kumar Dash
 ** Author URL: http://santoshdash.epizy.com/
 ** Github URL: https://github.com/quintuslabs/fashion-cube
 */

import React, { Component } from "react";
import HomeBanner from "../../components/HomeBanner";
import CategoryBanner from "../../components/CategoryBanner/CategoryBanner";
import Benefit from "../../components/Benefit";
import Advertisement from "../../components/Advertisement";
import FashionAIProducts from "../../components/FashionAIProducts";
import LoginRegister from "../../components/LoginRegisterModal";
import RecoPack from "../../components/RecoPack/RecoPack";

class Home extends Component {
  constructor(props) {
    super(props);
    this.state = {
      modalShow: false,
      login: true,
    };
  }

  componentDidMount() {
    // Clean up any stuck modal backdrop
    document.body.classList.remove('modal-open');
    document.body.style.paddingRight = '';
    const backdrop = document.querySelector('.modal-backdrop');
    if (backdrop) backdrop.parentNode.removeChild(backdrop);
  }

  showHideModal = () => {
    this.setState({ modalShow: false });
    document.body.classList.remove('modal-open');
    document.body.style.paddingRight = '';
    const backdrop = document.querySelector('.modal-backdrop');
    if (backdrop) backdrop.parentNode.removeChild(backdrop);
  };

  loginClicked = () => this.setState({ modalShow: true, login: true });
  registerClicked = () => this.setState({ modalShow: true, login: false });

  render() {
    return (
      <div>
        <HomeBanner />
        <CategoryBanner />
        <FashionAIProducts />
        <div style={{ maxWidth: 1280, margin: '0 auto', padding: '0 32px 56px' }}>
          <RecoPack
            title="Curated for You"
            subtitle="A complete look from your browsing — add your shape on any product page (Step 1 · Fit guide) to rank packs for your silhouette."
            kicker="Today's Edit"
            homepageLayout
          />
        </div>
        <Benefit />
        <Advertisement />
        <LoginRegister
          show={this.state.modalShow}
          login={this.state.login}
          registerClicked={() => this.registerClicked()}
          loginClicked={() => this.loginClicked()}
          onHide={() => this.showHideModal()}
        />
      </div>
    );
  }
}

export default Home;
